"""Validation of what arrives from the JS before writing to state (types, options and ranges)."""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Iterable
from datetime import date, datetime
from typing import Any

from ..icons import icon_svg

type Handler = Callable[..., Any]

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
_MAX_TAG_LEN = 64
_MAX_TAGS = 100

# ---------------------------------------------------------------- validation of what comes from the JS


def _same(a: Any, b: Any) -> bool:
    """Equality that does not confuse True with 1."""
    return isinstance(a, bool) == isinstance(b, bool) and a == b


def _clean_text(data: Any) -> str:
    if not isinstance(data, str):
        raise ValueError("text expected")
    return data


def _clean_bool(data: Any) -> bool:
    if not isinstance(data, bool):
        raise ValueError("boolean expected")
    return data


def _clean_number(
    data: Any, *, minimum: float | None = None, maximum: float | None = None, integer: bool = False
) -> int | float:
    if isinstance(data, bool) or not isinstance(data, (int, float)) or not math.isfinite(data):
        raise ValueError("number expected")
    if minimum is not None:
        data = max(data, minimum)
    if maximum is not None:
        data = min(data, maximum)
    return round(data) if integer else float(data)


def _clean_slider(data: Any, minimum: float, maximum: float, *, span: bool, integer: bool) -> Any:
    def one(value: Any) -> int | float:
        return _clean_number(value, minimum=minimum, maximum=maximum, integer=integer)

    if not span:
        return one(data)
    if not isinstance(data, (list, tuple)) or len(data) != 2:
        raise ValueError("range expected")
    low, high = one(data[0]), one(data[1])
    return (low, high) if low <= high else (high, low)


def _clean_choice(data: Any, values: list[Any]) -> Any:
    for value in values:
        if _same(data, value):
            return value
    raise ValueError("value not in options")


def _clean_choices(data: Any, values: list[Any]) -> tuple[Any, ...]:
    if not isinstance(data, (list, tuple)):
        raise ValueError("list expected")
    if len(data) > len(values):
        raise ValueError("more items than options")
    out: list[Any] = []
    for item in data:
        value = _clean_choice(item, values)
        if not any(_same(value, seen) for seen in out):
            out.append(value)
    return tuple(out)


def _today(today: date | None) -> str | None:
    """The day a component takes as today (ISO), checked; `None` leaves it to the browser clock."""
    if today is not None and (isinstance(today, datetime) or not isinstance(today, date)):
        raise ValueError("today must be a datetime.date")
    return today.isoformat() if today else None


def _clean_date(data: Any) -> str:
    if data == "":
        return ""
    if not isinstance(data, str) or not _DATE_RE.match(data):
        raise ValueError("ISO date expected (YYYY-MM-DD)")
    try:
        date.fromisoformat(data)
    except ValueError:
        raise ValueError("invalid date") from None
    return data


def _clean_color(data: Any) -> str:
    if not isinstance(data, str) or not _COLOR_RE.match(data):
        raise ValueError("#rrggbb color expected")
    return data.lower()


def _digits_cleaner(length: int) -> Callable[[Any], str]:
    def clean(data: Any) -> str:
        if not isinstance(data, str) or len(data) > length or (data and not (data.isascii() and data.isdigit())):
            raise ValueError("invalid code")
        return data

    return clean


def _clean_tags(data: Any) -> tuple[str, ...]:
    if not isinstance(data, (list, tuple)) or len(data) > _MAX_TAGS:
        raise ValueError("invalid tags")
    out: list[str] = []
    for item in data:
        if not isinstance(item, str):
            raise ValueError("tag is not text")
        tag = item.strip()
        if not tag or len(tag) > _MAX_TAG_LEN:
            raise ValueError("invalid tag")
        if tag not in out:
            out.append(tag)
    return tuple(out)


def _clean_rating(data: Any, maximum: int) -> int:
    if isinstance(data, bool) or not isinstance(data, int) or not 0 <= data <= maximum:
        raise ValueError("rating out of range")
    return data


def _clean_page(data: Any, pages: int) -> int:
    if isinstance(data, bool) or not isinstance(data, int):
        raise ValueError("page expected")
    return max(1, min(data, pages))


def _clean_handler(clean: Callable[[Any], Any], setter: Any) -> Handler | None:
    """Setter that validates the data before writing; None when the control only has a fixed value."""
    if setter is None:
        return None

    def handler(state: Any, data: Any) -> None:
        setter(state, clean(data))

    return handler


def _options(options: Iterable[Iterable[Any]]) -> list[dict[str, Any]]:
    """Normalize `(value, label[, icon or "dot:<tone>"])` for the JS."""
    out: list[dict[str, Any]] = []
    for option in options:
        value, label, *rest = option
        item: dict[str, Any] = {"value": value, "label": str(label)}
        if rest and rest[0]:
            # "dot:success" puts a status dot in place of the icon
            kind, _, tone = str(rest[0]).partition("dot:")
            if tone and not kind:
                item["dot"] = tone
            else:
                item["icon"] = icon_svg(rest[0])
        out.append(item)
    return out


def _values(options: list[dict[str, Any]]) -> list[Any]:
    return [option["value"] for option in options]


def _choice_cleaner(values: list[Any], *, multi: bool = False) -> Callable[[Any], Any]:
    def clean(data: Any) -> Any:
        return _clean_choices(data, values) if multi else _clean_choice(data, values)

    return clean
