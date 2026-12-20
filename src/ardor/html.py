"""Own HTML, safe by default: t-strings (PEP 750) and a generic element.

The fixed part of the t-string was written in the code and is trusted. What comes from `{...}` is data and is
escaped according to where it lands:

- text between tags → `html.escape`;
- attribute value → quoted and escaped; `True`/`False`/`None` turn the attribute on or off; list in
  `class`, dict in `style`;
- `on*=` → only accepts a Python function, which becomes a handler (`<button onclick={Dash.save}>`);
- `href`/`src` → rejects `javascript:` and `data:` (except images); `src` also takes what `media_url()` returns;
- t-string inside a t-string, or a list of them → trusted structure, goes in unescaped;
- `raw("...")` → the only way to skip escaping.
"""

from __future__ import annotations

import html
import re
from collections.abc import Callable, Iterable
from string.templatelib import Interpolation, Template
from typing import Any

from .media import Url
from .tree import Node

_ATTR_BEFORE = re.compile(r"([a-zA-Z_:][-a-zA-Z0-9_:.]*)=([\"']?)$")
_OPEN_TAG = re.compile(r"<[a-zA-Z][^<>]*$")  # the text inside a tag that is still open
_URL_ATTRS = frozenset({"href", "src", "action", "formaction", "xlink:href"})
_SAFE_URL = re.compile(r"^(https?:|mailto:|#|/|\./|\.\./|data:image/(png|jpe?g|gif|webp);)", re.IGNORECASE)
_RAW_TEXT = re.compile(r"<(script|style)\b[^>]*>[^<]*$", re.IGNORECASE)
_BLOCKED_TAGS = frozenset({"script", "iframe", "object", "embed", "base", "meta", "link"})


class raw(str):  # noqa: N801  lowercase on purpose: reads like a function
    """Mark a text as trusted HTML. It is the only way to skip escaping; use sparingly."""

    __slots__ = ()


def _text(value: object, handlers: dict[str, Callable[..., Any]]) -> str:
    if value is None or value is False:
        return ""
    if isinstance(value, Template):
        return render(value, handlers)
    if isinstance(value, raw):
        return str(value)
    if isinstance(value, Iterable) and not isinstance(value, str):
        return "".join(_text(v, handlers) for v in value)
    return html.escape(str(value))


def _attr(name: str, value: object, handlers: dict[str, Callable[..., Any]]) -> str:
    lower = name.lower()
    if lower.startswith("on"):
        if not callable(value):
            raise ValueError(f"{name}= takes only a Python function, not text (prevents injected JS)")
        handler_id = f"h{len(handlers) + 1}"
        handlers[handler_id] = value
        return f'data-on-{html.escape(lower[2:])}="{handler_id}"'
    if value is None or value is False:
        return ""
    if value is True:
        return name
    if isinstance(value, dict) and lower == "style":
        value = ";".join(f"{str(k).replace('_', '-')}:{v}" for k, v in value.items())
    elif isinstance(value, (list, tuple)) and lower == "class":
        value = " ".join(str(v) for v in value if v)
    text = str(value)
    local = lower == "src" and isinstance(value, Url)  # `media_url()` in a native window
    if lower in _URL_ATTRS and not (local or _SAFE_URL.match(text.strip())):
        raise ValueError(f"URL rejected in {name}=: {text!r}")
    return f'{name}="{html.escape(text, quote=True)}"'


def _convert(part: Interpolation) -> object:
    value = part.value
    if part.conversion == "r":
        value = repr(value)
    elif part.conversion == "s":
        value = str(value)
    elif part.conversion == "a":
        value = ascii(value)
    return format(value, part.format_spec) if part.format_spec else value


def _unquoted(out: list[str]) -> bool:
    """Is the current point inside an open tag and outside quotes? There, escaping does not hold back spaces or `=`."""
    tag = _OPEN_TAG.search("".join(out))
    if not tag:
        return False
    quote = ""
    for char in tag.group():
        if quote:
            quote = "" if char == quote else quote
        elif char in "\"'":
            quote = char
    return not quote


def render(template: Template, handlers: dict[str, Callable[..., Any]] | None = None) -> str:
    """Turn the t-string into HTML. The `on*=` functions go to `handlers` (id → function)."""
    handlers = {} if handlers is None else handlers
    strings, parts = template.strings, template.interpolations
    out = [strings[0]]
    for i, part in enumerate(parts):
        after = strings[i + 1]
        if _RAW_TEXT.search("".join(out)):
            raise ValueError("values inside <script> or <style> are not allowed; use JsComponent or css=")
        value = _convert(part)
        attr = _ATTR_BEFORE.search(out[-1])
        quote = attr.group(2) if attr else ""
        if attr and (not quote or after.startswith(quote)):
            # the value is the whole attribute (`href={x}` or `href="{x}"`): check and quote it here
            out[-1] = out[-1][: attr.start()]
            out.append(_attr(attr.group(1), value, handlers))
            after = after[len(quote) :]
        elif attr and (attr.group(1).lower() in _URL_ATTRS or attr.group(1).lower().startswith("on")):
            raise ValueError(f"in {attr.group(1)}= the value must be just the {{...}}, with no text around it")
        elif _unquoted(out):
            raise ValueError("a value inside a tag must be name={value} or quoted: unquoted, it creates attributes")
        else:
            out.append(_text(value, handlers))  # text, or part of a quoted attribute (escaping covers the quotes)
        out.append(after)
    return "".join(out)


class Html(Node):
    """A piece of HTML written as a t-string. Replaced whole when it changes: good for small pieces.

    ```python
    yield Html(t"<p class={tone}>{host.name} <button onclick={Dash.remove}>×</button></p>")
    ```
    """

    kind = "html"

    def __init__(self, template: Template, *, key: str | int | None = None, **props: Any) -> None:
        if not isinstance(template, Template):
            raise TypeError('Html takes a t-string: Html(t"<p>{text}</p>"); for trusted text use raw()')
        handlers: dict[str, Callable[..., Any]] = {}
        super().__init__(key=key, html=render(template, handlers), **props)
        for handler_id, fn in handlers.items():
            self.on(handler_id, fn)


class Element(Node):
    """Any HTML element, with escaped classes, style and attributes.

    `Element("section", Text("hi"), classes="hero", style={"gap": "1rem"}, attrs={"aria-label": "Top"})`
    """

    kind = "element"

    def __init__(
        self,
        tag: str,
        *children: Any,
        classes: str | list[str] | None = None,
        style: dict[str, Any] | None = None,
        attrs: dict[str, str] | None = None,
        text: str | None = None,
        on_click: Callable[..., Any] | None = None,
        key: str | int | None = None,
    ) -> None:
        if tag.lower() in _BLOCKED_TAGS or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9-]*", tag):
            raise ValueError(f"Element does not create <{tag}>")
        safe_attrs = {}
        for name, value in (attrs or {}).items():
            if name.lower().startswith("on"):
                raise ValueError(f"{name}: use on_click= (a Python function), not JS in an attribute")
            if name.lower() in _URL_ATTRS and not _SAFE_URL.match(str(value).strip()):
                raise ValueError(f"URL rejected in {name}=: {value!r}")
            safe_attrs[name] = str(value)
        cls = " ".join(classes) if isinstance(classes, list) else classes
        super().__init__(*children, key=key, tag=tag.lower(), cls=cls, css=style, attrs=safe_attrs or None, text=text)
        self.on("click", on_click)
