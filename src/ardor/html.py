"""HTML próprio, seguro por padrão: t-strings (PEP 750) e um elemento genérico.

A parte fixa da t-string foi escrita no código e é confiável. O que vem de `{...}` é dado e é escapado
conforme o lugar onde cai:

- texto entre tags → `html.escape`;
- valor de atributo → entre aspas e escapado; `True`/`False`/`None` ligam ou desligam o atributo; lista em
  `class`, dict em `style`;
- `on*=` → só aceita uma função Python, que vira um handler (`<button onclick={Dash.save}>`);
- `href`/`src` → recusa `javascript:` e `data:` (exceto imagem);
- t-string dentro de t-string, ou uma lista delas → estrutura confiável, entra sem escapar;
- `raw("...")` → o único jeito de pular o escape.
"""

from __future__ import annotations

import html
import re
from collections.abc import Callable, Iterable
from string.templatelib import Interpolation, Template
from typing import Any

from .tree import Node

_ATTR_BEFORE = re.compile(r"([a-zA-Z_:][-a-zA-Z0-9_:.]*)=([\"']?)$")
_OPEN_TAG = re.compile(r"<[a-zA-Z][^<>]*$")  # o texto para dentro de uma tag ainda aberta
_URL_ATTRS = frozenset({"href", "src", "action", "formaction", "xlink:href"})
_SAFE_URL = re.compile(r"^(https?:|mailto:|#|/|\./|\.\./|data:image/(png|jpe?g|gif|webp);)", re.IGNORECASE)
_RAW_TEXT = re.compile(r"<(script|style)\b[^>]*>[^<]*$", re.IGNORECASE)
_BLOCKED_TAGS = frozenset({"script", "iframe", "object", "embed", "base", "meta", "link"})


class raw(str):  # noqa: N801  minúsculo de propósito: lê como uma função
    """Marca um texto como HTML confiável. É o único jeito de pular o escape; use pouco."""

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
            raise ValueError(f"{name}= aceita só uma função Python, não texto (evita JS injetado)")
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
    if lower in _URL_ATTRS and not _SAFE_URL.match(text.strip()):
        raise ValueError(f"URL recusada em {name}=: {text!r}")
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
    """O ponto atual está dentro de uma tag aberta e fora de aspas? Ali o escape não segura espaço nem `=`."""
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
    """Transforma a t-string em HTML. As funções de `on*=` vão para `handlers` (id → função)."""
    handlers = {} if handlers is None else handlers
    strings, parts = template.strings, template.interpolations
    out = [strings[0]]
    for i, part in enumerate(parts):
        after = strings[i + 1]
        if _RAW_TEXT.search("".join(out)):
            raise ValueError("valores dentro de <script> ou <style> não são aceitos; use JsComponent ou css=")
        value = _convert(part)
        attr = _ATTR_BEFORE.search(out[-1])
        quote = attr.group(2) if attr else ""
        if attr and (not quote or after.startswith(quote)):
            # o valor é o atributo inteiro (`href={x}` ou `href="{x}"`): checa e põe aspas aqui
            out[-1] = out[-1][: attr.start()]
            out.append(_attr(attr.group(1), value, handlers))
            after = after[len(quote) :]
        elif attr and (attr.group(1).lower() in _URL_ATTRS or attr.group(1).lower().startswith("on")):
            raise ValueError(f"em {attr.group(1)}= o valor precisa ser só o {{...}}, sem texto junto")
        elif _unquoted(out):
            raise ValueError(
                "valor dentro de uma tag só como nome={valor} ou entre aspas: sem aspas ele cria atributos"
            )
        else:
            out.append(_text(value, handlers))  # texto, ou parte de um atributo entre aspas (o escape cobre as aspas)
        out.append(after)
    return "".join(out)


class Html(Node):
    """Um pedaço de HTML escrito com t-string. Trocado inteiro quando muda: bom para pedaços pequenos.

    ```python
    yield Html(t"<p class={tone}>{host.name} <button onclick={Dash.remove}>×</button></p>")
    ```
    """

    kind = "html"

    def __init__(self, template: Template, *, key: str | int | None = None, **props: Any) -> None:
        if not isinstance(template, Template):
            raise TypeError('Html recebe uma t-string: Html(t"<p>{texto}</p>"); para texto confiável use raw()')
        handlers: dict[str, Callable[..., Any]] = {}
        super().__init__(key=key, html=render(template, handlers), **props)
        for handler_id, fn in handlers.items():
            self.on(handler_id, fn)


class Element(Node):
    """Um elemento HTML qualquer, com classes, estilo e atributos escapados.

    `Element("section", Text("oi"), classes="hero", style={"gap": "1rem"}, attrs={"aria-label": "Topo"})`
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
            raise ValueError(f"Element não cria <{tag}>")
        safe_attrs = {}
        for name, value in (attrs or {}).items():
            if name.lower().startswith("on"):
                raise ValueError(f"{name}: use on_click= (uma função Python), não JS em atributo")
            if name.lower() in _URL_ATTRS and not _SAFE_URL.match(str(value).strip()):
                raise ValueError(f"URL recusada em {name}=: {value!r}")
            safe_attrs[name] = str(value)
        cls = " ".join(classes) if isinstance(classes, list) else classes
        super().__init__(*children, key=key, tag=tag.lower(), cls=cls, css=style, attrs=safe_attrs or None, text=text)
        self.on("click", on_click)
