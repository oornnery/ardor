"""What an LLM chat adds: composer triggers, context usage, sources, message meta and versions."""

from __future__ import annotations

import math
import re
from collections.abc import Iterable
from typing import Any
from urllib.parse import urlsplit

from ...icons import icon_svg
from ...l10n import format_money, format_number, format_percent, t
from ...tree import Node

_MAX_COMMANDS = 100
_MAX_MENTIONS = 200
_MAX_VALUE = 200  # a command name or a mention value
_MAX_TEXT = 200  # a description, a meta item, a source title
_MAX_META = 8
_ENTRY_PARTS = 3  # name, description, icon
_MAX_SOURCES = 20
_WARN_PCT = 75
_DANGER_PCT = 90
_THOUSAND = 1000
_MAX_CONTEXT = 50
_NUMBER_LABELS = {"input": "chat.input", "output": "chat.output", "cache": "chat.cache", "cost": "chat.cost"}
_HTTP_URL = re.compile(r"https?://[^\s/?#]+\S*", re.IGNORECASE)


def _text(value: object, what: str, limit: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"{what} must be a text of 1 to {limit} characters, got {value!r}")
    return value


def _entries(items: Iterable[Any], owner: str, limit: int, *, path: bool = False) -> list[dict[str, Any]]:
    """`"name"`, `(name, description)` or `(name, description, icon)` as the dicts the page lists; with `path=True`
    a fourth part, `path`, is a muted text shown after the label."""
    entries = []
    size = _ENTRY_PARTS + path
    for item in tuple(items):
        parts = (item,) if isinstance(item, str) else tuple(item)
        if not 1 <= len(parts) <= size:
            raise ValueError(f"{owner}: each item is a name or a tuple of up to {size} parts, got {item!r}")
        name, description, icon, where = (*parts, None, None, None)[:4]
        if not isinstance(name, str) or any(c.isspace() for c in name):
            raise ValueError(f"{owner}: a name has no spaces, got {name!r}")
        entries.append(
            {
                "name": _text(name, f"{owner}: a name", _MAX_VALUE),
                "description": _text(description, f"{owner}: a description", _MAX_TEXT) if description else None,
                "icon": icon_svg(icon) if icon else None,
                **({"path": _text(where, f"{owner}: a path", _MAX_TEXT)} if where else {}),
            }
        )
    if len(entries) > limit:
        raise ValueError(f"{owner}: at most {limit} items, got {len(entries)}")
    return entries


def _commands(items: Iterable[Any]) -> list[dict[str, Any]]:
    return _entries(items, "ChatInput commands", _MAX_COMMANDS)


def _mentions(items: Iterable[Any]) -> list[dict[str, Any]]:
    return _entries(items, "ChatInput mentions", _MAX_MENTIONS)


def _meta(items: Iterable[Any]) -> list[dict[str, Any]]:
    """Meta items: a text, or `(icon, text)`."""
    out = []
    for item in tuple(items):
        icon, text = (None, item) if isinstance(item, str) else item
        out.append({"text": _text(text, "ChatMessage meta item", _MAX_TEXT), "icon": icon_svg(icon) if icon else None})
    if len(out) > _MAX_META:
        raise ValueError(f"ChatMessage: at most {_MAX_META} meta items, got {len(out)}")
    return out


def _version(version: object) -> list[int] | None:
    if version is None:
        return None
    try:
        current, total = version  # ty: ignore[not-iterable]
    except TypeError, ValueError:
        raise ValueError(f"ChatMessage: version must be (current, total), got {version!r}") from None
    if any(isinstance(n, bool) or not isinstance(n, int) for n in (current, total)) or not 1 <= current <= total:
        raise ValueError(f"ChatMessage: version must be (current, total) with 1 <= current <= total, got {version!r}")
    return [current, total]


def _clean_version(data: object, total: int) -> int:
    if isinstance(data, bool) or not isinstance(data, int) or not 1 <= data <= total:
        raise ValueError(f"version from 1 to {total} expected")
    return data


def _short(count: float) -> str:
    """12400 -> "12.4k", 200000 -> "200k"."""
    for size, suffix in ((_THOUSAND**2, "M"), (_THOUSAND, "k")):
        if count >= size:
            return format_number(count / size, digits=(0, 1)) + suffix
    return format_number(count, digits=(0, 2))


def _amount(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError(f"ChatUsage: {name} must be a number of 0 or more, got {value!r}")
    return value


def _context_items(items: Iterable[Any]) -> list[dict[str, Any]]:
    """`"name"`, `(name, detail)` or `(name, detail, icon)`: a file or another thing in the context."""
    out = []
    for item in tuple(items):
        parts = (item,) if isinstance(item, str) else tuple(item)
        name, detail, icon = (*parts, None, None)[:3]
        out.append(
            {
                "name": _text(name, "ChatUsage: an item name", _MAX_TEXT),
                "detail": _text(detail, "ChatUsage: an item detail", _MAX_TEXT) if detail else None,
                "icon": icon_svg(icon) if icon else None,
            }
        )
    if len(out) > _MAX_CONTEXT:
        raise ValueError(f"ChatUsage: at most {_MAX_CONTEXT} items, got {len(out)}")
    return out


def _details(
    used: float, total: float, pct: int, unit: str, numbers: dict[str, Any], items: Iterable[Any]
) -> dict[str, Any]:
    """What the popover of the ring shows: the numbers, then what is in the context."""
    rows = [[unit.capitalize(), f"{_short(used)} / {_short(total)} ({format_percent(pct, digits=0)})"]]
    for key, value in numbers.items():
        if value is not None:
            text = (
                value
                if isinstance(value, str)
                else format_money(_amount(value, key))
                if key == "cost"
                else _short(_amount(value, key))
            )
            rows.append([t(_NUMBER_LABELS[key]), text])
    return {
        "title": t("chat.context"),
        "rows": rows,
        "items_title": t("chat.in_context"),
        "items": _context_items(items),
    }


class ChatUsage(Node):
    """Context usage: a small ring that fills as `used` approaches `total`, with a hint like "12.4k of 200k tokens
    (6%)". From 75% it turns warning, from 90% destructive. `label` names what is counted (default "tokens").
    One of the `ChatInput` controls: `ChatInput(s.draft, ChatUsage(12400, 200000))`.

    With any of `input`, `output`, `cache` (token counts), `cost` (a number in the locale currency, or a text) or
    `items` (what is in the context: `"name"`, `(name, detail)` or `(name, detail, icon)`, such as the attached
    files), the ring is a button that opens a popover with those numbers and the list."""

    kind = "chat-usage"

    def __init__(
        self,
        used: float,
        total: float,
        label: str | None = None,
        *,
        input: float | None = None,
        output: float | None = None,
        cache: float | None = None,
        cost: float | str | None = None,
        items: Iterable[Any] = (),
        **props: Any,
    ) -> None:
        used, total = _amount(used, "used"), _amount(total, "total")
        if total <= 0:
            raise ValueError(f"ChatUsage: total must be above 0, got {total!r}")
        unit = t("chat.tokens") if label is None else _text(label, "ChatUsage: label", _MAX_TEXT)
        pct = round(used / total * 100)
        text = t("chat.usage", used=_short(used), total=_short(total), unit=unit, pct=format_percent(pct, digits=0))
        tone = "danger" if pct >= _DANGER_PCT else "warning" if pct >= _WARN_PCT else None
        props.setdefault("tooltip", text)
        numbers = {"input": input, "output": output, "cache": cache, "cost": cost}
        items = tuple(items)
        more = any(v is not None for v in numbers.values()) or bool(items)
        details = _details(used, total, pct, unit, numbers, items) if more else None
        super().__init__(text=text, pct=min(pct, 100), tone=tone, details=details, **props)


class ChatSources(Node):
    """Numbered source chips (number, title and host) under a `ChatMessage`: `ChatSources(("Docs", "https://x.dev/a"))`.
    Each opens its link in the browser; only http and https links are accepted. No favicon is fetched."""

    kind = "chat-sources"

    def __init__(self, *sources: tuple[str, str], **props: Any) -> None:
        if len(sources) > _MAX_SOURCES:
            raise ValueError(f"ChatSources: at most {_MAX_SOURCES} sources, got {len(sources)}")
        items = []
        for source in sources:
            try:
                title, url = source
            except TypeError, ValueError:
                raise ValueError(f"ChatSources: each source is (title, url), got {source!r}") from None
            _text(title, "ChatSources: a title", _MAX_TEXT)
            if not isinstance(url, str) or not _HTTP_URL.fullmatch(url) or not url.isprintable():
                raise ValueError(f"ChatSources: url must be http or https, got {url!r}")
            items.append({"title": title, "url": url, "host": (urlsplit(url).hostname or "").removeprefix("www.")})
        super().__init__(items=items, **props)
