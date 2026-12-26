"""Content: headings, cards, tags, icons, notices, progress, visual lists...

Text coming from Python goes to the JS as a prop and is written with `textContent`. Only Lucide icons and the
chart SVG use `innerHTML` (lib data, with labels escaped in Python).
"""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Callable, Iterable, Mapping
from typing import Any, Literal
from urllib.parse import urlsplit

from ..effects.effects import go
from ..icons import icon_svg
from ..l10n import pick
from ..tree import UNSET, Node, bind
from ._validate import _clean_number
from .markdown import code_block, highlight_tokens, inline_html, render_markdown
from .overlay import Tooltip

type Handler = Callable[..., Any]
type Tone = Literal["default", "secondary", "outline", "success", "warning", "destructive", "info"]
type AlertTone = Literal["default", "info", "success", "warning", "destructive"]
type ImageFit = Literal["cover", "contain", "fill", "none", "scale-down"]
type AvatarSize = Literal["sm", "md", "lg"] | int | float

# Safe schemes only: no javascript: or data: in links.
_SAFE_HREF = re.compile(r"^(?:https?:|mailto:|#|/(?!/)|\.\.?/)", re.IGNORECASE)


_IMAGE_DATA = re.compile(r"^data:image/(?:png|jpe?g|gif|webp|svg\+xml)[;,]", re.IGNORECASE)


def _inside_host(host: str) -> bool:
    """`localhost` or a loopback, private-network or link-local IP: the page must not fetch there for foreign data."""
    if host.lower() == "localhost" or host.lower().endswith(".localhost"):
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.is_loopback or ip.is_private or ip.is_link_local


def _image_src(src: str, who: str) -> str:
    """Check the `src` of an image: outbound `http(s)`, `data:image/…`, `file:` or a path.

    A URL coming from untrusted data (profile avatar, message) must not make the page fetch from
    `localhost` or the internal network, nor use another scheme. `trusted=True` on the component skips the check.
    """
    url = urlsplit(src.strip())
    if len(url.scheme) <= 1 and not src.strip().startswith("//"):  # a path (or `C:\…` on Windows)
        return src
    if url.scheme == "file" or _IMAGE_DATA.match(src.strip()):
        return src
    if url.scheme in ("http", "https") and url.hostname and not _inside_host(url.hostname):
        return src
    raise ValueError(f"{who}: src refused: {src!r} (use trusted=True if the address is yours)")


class Heading(Node):
    """`<h1>`–`<h4>` heading: `Heading("Gallery", level=2)`."""

    kind = "heading"

    def __init__(self, text: str, level: int = 1, **props: Any) -> None:
        if level not in (1, 2, 3, 4):
            raise ValueError(f"Heading: level must be 1 to 4, got {level!r}")
        super().__init__(text=text, level=level, **props)


class Card(Node):
    """Card with optional `title`/`description`; children go in the body, `CardAction` beside the title and
    `CardFooter` in the footer. `icon` (Lucide) comes before the title and `meta` after it, muted ("20 of 21 ready")."""

    kind = "card"

    def __init__(
        self,
        *children: Any,
        title: str | None = None,
        description: str | None = None,
        icon: str | None = None,
        meta: str | None = None,
        **props: Any,
    ) -> None:
        super().__init__(
            *children,
            title=title,
            description=description,
            description_html=inline_html(description),
            icon=icon_svg(icon) if icon else None,
            meta=meta,
            **props,
        )


class CardAction(Node):
    """Actions in the `Card` header corner (a "Logs ›" link, an icon button)."""

    kind = "card-action"

    def __init__(self, *children: Any, **props: Any) -> None:
        super().__init__(*children, **props)


class CardFooter(Node):
    """`Card` footer, with actions aligned right."""

    kind = "card-footer"

    def __init__(self, *children: Any, **props: Any) -> None:
        super().__init__(*children, **props)


class Stat(Node):
    """Highlighted number with a label and optional change (`delta="+4%"`, `tone="success"`).

    `size="sm"` becomes the compact panel box; `dot="destructive"` puts a status dot before the value.
    """

    kind = "stat"

    def __init__(
        self,
        label: str,
        value: Any = "",
        *,
        delta: str | None = None,
        tone: str | None = None,
        dot: Tone | None = None,
        size: Literal["default", "sm"] = "default",
        **props: Any,
    ) -> None:
        super().__init__(label=label, value=str(value), delta=delta, tone=tone, dot=dot, size=size, **props)


class Badge(Node):
    """Short label; `tone` changes the color. `dot=True` puts a dot in the text color; `dot="success"` picks the color
    (neutral pill with a green dot: `Badge("Recording", tone="outline", dot="success")`)."""

    kind = "badge"

    def __init__(self, text: str = "", *, tone: Tone = "default", dot: bool | Tone = False, **props: Any) -> None:
        super().__init__(text=text, tone=tone, dot=dot or None, **props)


class Icon(Node):
    """Lucide icon by name: `Icon("server", size=18)`."""

    kind = "icon"

    def __init__(self, name: str, *, size: int = 16, **props: Any) -> None:
        super().__init__(svg=icon_svg(name), size=int(size), **props)


def _initials(name: str) -> str:
    words = [word for word in name.split() if word]
    if not words:
        return "?"
    if len(words) == 1:
        return words[0][:2].upper()
    return (words[0][0] + words[-1][0]).upper()


class Avatar(Node):
    """Photo (`src`) or the initials of `name` when there is no image.

    `size`: "sm", "md" (default), "lg" or a number on the common scale (4 = 1rem), like `width`. `src` follows the
    rule of `Image` (no `localhost` or internal network without `trusted=True`).
    """

    kind = "avatar"

    def __init__(
        self, *, src: str | None = None, name: str = "", size: AvatarSize = "md", trusted: bool = False, **props: Any
    ) -> None:
        if isinstance(size, bool) or not (size in ("sm", "md", "lg") or isinstance(size, int | float)):
            raise ValueError(f"Avatar: size must be 'sm', 'md', 'lg' or a number, got {size!r}")
        if src and not trusted:
            _image_src(src, "Avatar")
        super().__init__(src=src, initials=_initials(name), name=name, size=size, **props)


class AvatarGroup(Node):
    """Overlapping avatars: `AvatarGroup(Avatar(...), Avatar(...), max=4, size="sm")`.

    Past `max`, the rest becomes a "+N" with the names as a hint. `size` (that of `Avatar`) applies to all.
    """

    kind = "avatar-group"

    def __init__(self, *avatars: Avatar, max: int = 4, size: AvatarSize | None = None, **props: Any) -> None:
        if isinstance(max, bool) or not isinstance(max, int) or max < 1:
            raise ValueError(f"AvatarGroup: max must be an integer >= 1, got {max!r}")
        if not all(isinstance(a, Avatar) for a in avatars):
            raise ValueError("AvatarGroup: children must be Avatar")
        if size is not None:
            Avatar(size=size)  # validate the size like Avatar
            for avatar in avatars:
                avatar.props["size"] = size
        shown, hidden = avatars[:max], avatars[max:]
        children: list[Node] = list(shown)
        if hidden:
            names = ", ".join(a.props["name"] for a in hidden if a.props.get("name"))
            more = Avatar(
                name=f"+{len(hidden)}", size=size or "md", focusable=bool(names) or None
            )  # Tab shows the hint
            children.append(Tooltip(more, names) if names else more)
        super().__init__(*children, **props)


class Image(Node):
    """Local, remote or `data:` image; `fit` is the `object-fit` (cover/contain/...).

    `src` accepts a path, `file:`, `data:image/…` and outbound `http(s)`. An address on `localhost` or the internal
    network and other schemes raise `ValueError`, so a URL from foreign data does not make the page
    fetch where it should not; `trusted=True` lifts it when the address is yours. A remote image goes without `Referer`.
    """

    kind = "image"

    def __init__(
        self, src: str, *, alt: str = "", fit: ImageFit = "cover", trusted: bool = False, **props: Any
    ) -> None:
        super().__init__(src=src if trusted else _image_src(src, "Image"), alt=alt, fit=fit, **props)


class Link(Node):
    """External link (`href`, opens in a new tab) or internal (`on_click` + `value=`, or `to="orders"` for a page)."""

    kind = "link"

    def __init__(
        self,
        text: str = "",
        *,
        href: str | None = None,
        on_click: Handler | None = None,
        value: Any = UNSET,
        to: str | None = None,
        **props: Any,
    ) -> None:
        if to is not None:
            on_click, value = go, to
        if href is not None and not _SAFE_HREF.match(href.strip()):
            raise ValueError(f"Link: unsafe href: {href!r}")
        super().__init__(text=text, href=href, **props)
        self.on("click", on_click, value)


class Kbd(Node):
    """Key or shortcut: `Kbd("Ctrl+K")`."""

    kind = "kbd"

    def __init__(self, text: str = "", **props: Any) -> None:
        super().__init__(text=text, **props)


class Code(Node):
    """Code block with a copy button. `lang` (python, js, json, bash) turns on syntax highlight.

    `Code("print('hi')", lang="python")`

    For a language the lib does not know, pass the tokens already split: `Code(tokens=[("SELECT", "keyword"),
    (" ", "name"), ("1", "number")])`. Classes: name (no color), keyword, string, number, comment, function,
    builtin, decorator, tag, attribute, punctuation. The text is always escaped; a class outside the list raises
    `ValueError`. Not valid together with `text`.
    """

    kind = "code"

    def __init__(
        self,
        text: str = "",
        *,
        lang: str = "",
        tokens: Iterable[tuple[str, str]] | None = None,
        **props: Any,
    ) -> None:
        if tokens is None:
            super().__init__(text=text, lang=lang or None, html=code_block(text, lang), **props)
            return
        if text:
            raise ValueError("Code: use text or tokens, not both")
        tokens = list(tokens)
        body = highlight_tokens(tokens)
        super().__init__(
            text="".join(t[0] for t in tokens), lang=lang or None, html=code_block("", lang, body), **props
        )


class Markdown(Node):
    """Markdown text: `#`–`####` headings, paragraphs, **bold**, *italic*, `code`, ```lang blocks,
    `-` and `1.` lists, links (http, https, mailto), `>` quote and `---`. Everything else is escaped text.
    A backslash before ASCII punctuation makes it literal: escape text the app did not write with it.
    Each heading has a stable id (`markdown_outline(text)` lists them, for an `Outline`)."""

    kind = "markdown"

    def __init__(self, text: str = "", **props: Any) -> None:
        super().__init__(text=text, html=render_markdown(text, ids=True), **props)


class Empty(Node):
    """Empty state: icon, title, description and action (children)."""

    kind = "empty"

    def __init__(
        self,
        *children: Any,
        icon: str | None = None,
        title: str | None = None,
        description: str | None = None,
        **props: Any,
    ) -> None:
        super().__init__(
            *children,
            icon=icon_svg(icon) if icon else None,
            title=title,
            description=description,
            title_html=inline_html(title),
            description_html=inline_html(description),
            **props,
        )


class Skeleton(Node):
    """Pulsing loading block; accepts `width`/`height` on the common scale (4 = 1rem) or CSS."""

    kind = "skeleton"

    def __init__(self, *, width: int | str | None = None, height: int | str | None = None, **props: Any) -> None:
        super().__init__(width=width, height=height, **props)


class Alert(Node):
    """Fixed notice on the page, with tone and optional Lucide icon. `on_close` shows the close button."""

    kind = "alert"

    def __init__(
        self,
        title: str | None = None,
        text: str | None = None,
        *,
        tone: AlertTone = "default",
        icon: str | None = None,
        on_close: Handler | None = None,
        close_label: str | None = None,
        **props: Any,
    ) -> None:
        super().__init__(
            close_label=pick(close_label, "alert.close"),
            title=title,
            text=text,
            title_html=inline_html(title),
            text_html=inline_html(text),
            tone=tone,
            icon=icon_svg(icon) if icon else None,
            **props,
        )
        self.on("close", on_close)


class Progress(Node):
    """Progress bar (`<progress>`). `value` from 0 to `max`; `None` = indeterminate.

    `label` is the name for screen readers; `show_label=True` also writes it above the bar and `show_value=True`
    shows the percentage beside the bar.
    """

    kind = "progress"

    def __init__(
        self,
        value: float | None = None,
        *,
        max: float = 100,
        label: str | None = None,
        show_value: bool = False,
        show_label: bool = False,
        **props: Any,
    ) -> None:
        if max <= 0:
            raise ValueError("Progress: max must be positive")
        if value is not None and not 0 <= value <= max:
            raise ValueError(f"Progress: value must be between 0 and {max}")
        super().__init__(
            value=value,
            indeterminate=value is None,
            max=float(max),
            label=label,
            show_value=show_value or None,
            show_label=show_label or None,
            **props,
        )


class Spinner(Node):
    """Circular loading indicator (`role=status`)."""

    kind = "spinner"

    def __init__(self, *, label: str | None = None, **props: Any) -> None:
        super().__init__(label=pick(label, "common.loading"), **props)


TIMELINE_TONES = ("success", "warning", "info", "destructive")


def _timeline_entry(item: Any) -> list[Any]:
    """`(title, text, time)`, with a 4th item `{"icon":, "tone":}`, or a dict `{"title":, "text":, "time":,
    "icon":, "tone":}`."""
    if isinstance(item, Mapping):
        parts, opts = [item.get("title", ""), item.get("text", ""), item.get("time", "")], item
    else:
        parts = list(item[:3])
        opts = item[3] if len(item) > 3 else {}
    entry: list[Any] = [str(part) for part in parts] + [""] * (3 - len(parts))
    extra: dict[str, Any] = {}
    if opts.get("icon"):
        extra["icon"] = icon_svg(opts["icon"])
    if opts.get("tone"):
        if opts["tone"] not in TIMELINE_TONES:
            raise ValueError(f"Timeline: tone must be one of {', '.join(TIMELINE_TONES)}")
        extra["tone"] = opts["tone"]
    return [*entry, extra] if extra else entry


class Timeline(Node):
    """Events in order: `items=[(title, text, time)]`. A 4th item `{"icon": "check", "tone": "success"}`
    (or a dict with `title`, `text`, `time`, `icon`, `tone`) puts an icon and color on the event."""

    kind = "timeline"

    def __init__(self, items: Iterable[Any] = (), **props: Any) -> None:
        structured = [_timeline_entry(item) for item in items]
        super().__init__(items=structured, **props)


def _step_entry(step: Any) -> list[str]:
    if isinstance(step, str):
        return [step, ""]
    parts = [str(part) for part in step]
    return [parts[0] if parts else "", parts[1] if len(parts) > 1 else ""]


class Stepper(Node):
    """Steps of a wizard; `current` is the active index (0-based), and `len(steps)` marks every step done.

    With `on_change=` (or `current` bound to a field) the steps become buttons and emit the index. `error=` marks
    a step with an error; `orientation="vertical"` stacks the steps.
    """

    kind = "stepper"

    def __init__(
        self,
        steps: Iterable[str | tuple[str, ...]] = (),
        *,
        current: Any = 0,
        on_change: Handler | None = None,
        orientation: Literal["horizontal", "vertical"] = "horizontal",
        error: int | None = None,
        **props: Any,
    ) -> None:
        if orientation not in ("horizontal", "vertical"):
            raise ValueError("Stepper: orientation must be 'horizontal' or 'vertical'")
        position, setter = bind(current, kind="Stepper")
        structured = [_step_entry(step) for step in steps]
        last = len(structured) - 1
        if error is not None and not 0 <= error <= last:
            raise ValueError(f"Stepper: error must be an index from 0 to {last}")
        handler = on_change or setter
        super().__init__(
            steps=structured,
            current=int(position),
            error=error,
            orientation=orientation if orientation != "horizontal" else None,
            clickable=handler is not None or None,
            **props,
        )
        self.on("change", handler, clean=lambda data: _clean_number(data, minimum=0, maximum=last, integer=True))
