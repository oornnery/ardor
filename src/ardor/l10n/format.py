"""Formatters and the number parser. The page has a twin of each one (`UI.fmt` in `frontend/src/05-l10n.js`) that
gives the same text for the same input; both round half away from zero on the shortest decimal form of the number.

CSV helpers and other exchange formats do not use these: they stay locale-independent (ISO dates, `.` decimals).
"""

from __future__ import annotations

import re
from datetime import date, datetime, time
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from .active import current
from .locale import Locale
from .names import ZERO_DECIMALS

_FIELD = re.compile(r"\{(\w+)\}")
MONEY_DIGITS = 2
PERCENT_DIGITS = 1
FLOAT_DIGITS = 2  # a float with `digits=None`
DATE_STYLES = ("short", "medium", "long", "month_year", "day_month", "full")
Digits = int | tuple[int, int] | None


def _locale(locale: Locale | str | None) -> Locale:
    return current().locale if locale is None else Locale.of(locale)


def _decimal(value: Any) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise TypeError(f"not a number: {value!r}")
    number = Decimal(repr(value)) if isinstance(value, float) else Decimal(value)
    if not number.is_finite():
        raise ValueError(f"not a finite number: {value!r}")
    return number


def _group(digits: str, sep: str) -> str:
    head = len(digits) % 3 or 3
    return sep.join([digits[:head], *(digits[i : i + 3] for i in range(head, len(digits), 3))])


def _bounds(value: Any, digits: Digits) -> tuple[int, int]:
    """(least, most) decimals shown."""
    if digits is None:
        return (0, 0) if isinstance(value, int) else (FLOAT_DIGITS, FLOAT_DIGITS)
    return (digits, digits) if isinstance(digits, int) else digits


def _number(value: Any, loc: Locale, digits: Digits) -> str:
    low, high = _bounds(value, digits)
    rounded = _decimal(value).quantize(Decimal(1).scaleb(-high), ROUND_HALF_UP)
    whole, _, frac = f"{abs(rounded):f}".partition(".")
    frac = frac.rstrip("0").ljust(low, "0")
    text = _group(whole, loc.group) + (loc.decimal + frac if frac else "")
    return f"-{text}" if rounded < 0 else text


def format_number(value: Any, locale: Locale | str | None = None, *, digits: Digits = None) -> str:
    """`1234.5` → `1,234.50`. `digits` is the exact count of decimals, or `(min, max)`; by default an int has none and
    a float has two. `locale` is the app's when left out."""
    return _number(value, _locale(locale), digits)


def format_money(value: Any, locale: Locale | str | None = None, *, currency: str | None = None) -> str:
    """`1234.5` → `$1,234.50` (`R$ 1.234,50`, `1.234,50 €`); 0 decimals in currencies such as JPY."""
    loc = _locale(locale)
    code = currency or loc.currency
    digits = 0 if code in ZERO_DECIMALS else MONEY_DIGITS
    names = loc.names
    text = _number(abs(_decimal(value)), loc, digits)
    symbol = loc.symbol if code == loc.currency else Locale(currency=code).symbol
    body = f"{text}{names.money_gap}{symbol}" if names.money_after else f"{symbol}{names.money_gap}{text}"
    negative = _decimal(value).quantize(Decimal(1).scaleb(-digits), ROUND_HALF_UP) < 0
    return f"-{body}" if negative else body


def format_percent(value: Any, locale: Locale | str | None = None, *, digits: Digits = PERCENT_DIGITS) -> str:
    """`12.5` → `12.5%`: the value is already in percent points."""
    loc = _locale(locale)
    return f"{_number(value, loc, digits)}{loc.names.percent_gap}%"


def _fill(pattern: str, fields: dict[str, str]) -> str:
    return _FIELD.sub(lambda m: fields[m.group(1)], pattern)


def _date_fields(d: date, loc: Locale) -> dict[str, str]:
    names = loc.names
    return {
        "d": str(d.day),
        "dd": f"{d.day:02d}",
        "m": str(d.month),
        "mm": f"{d.month:02d}",
        "mmm": names.months_short[d.month - 1],
        "mmmm": names.months[d.month - 1],
        "yyyy": f"{d.year:04d}",
        "wd": names.weekdays_short[d.weekday()],
        "wwd": names.weekdays[d.weekday()],
    }


def _time_fields(t: time) -> dict[str, str]:
    return {
        "H": str(t.hour),
        "HH": f"{t.hour:02d}",
        "h": str(t.hour % 12 or 12),
        "mi": f"{t.minute:02d}",
        "ss": f"{t.second:02d}",
        "ap": "AM" if t.hour < 12 else "PM",
    }


def format_date(value: date, locale: Locale | str | None = None, *, style: str = "short") -> str:
    """`short` (21/12/2026), `medium` (21 Dec 2026), `long` (21 December 2026); also `month_year`, `day_month` and
    `full` (with the weekday). A `datetime` shows its date."""
    loc = _locale(locale)
    if isinstance(value, datetime):
        value = _in_zone(value, loc)
    if style not in DATE_STYLES:
        raise ValueError(f"unknown date style {style!r}; use {', '.join(DATE_STYLES)}")
    return _fill(loc.patterns()[style], _date_fields(value, loc))


def format_time(value: time | datetime, locale: Locale | str | None = None, *, seconds: bool = False) -> str:
    """`15:05` or `3:05 PM` by the locale's clock; `seconds=True` adds `:09`. An aware `datetime` is converted to the
    locale's time zone first."""
    loc = _locale(locale)
    if isinstance(value, datetime):
        value = _in_zone(value, loc).time()
    return _fill(loc.patterns()["time_seconds" if seconds else "time"], _time_fields(value))


def _in_zone(value: datetime, loc: Locale) -> datetime:
    zone = loc.zone
    return value.astimezone(zone) if zone is not None and value.tzinfo is not None else value


def format_datetime(
    value: datetime, locale: Locale | str | None = None, *, style: str = "short", seconds: bool = False
) -> str:
    """Date and time: `21/12/2026 15:05`. An aware `datetime` goes to the locale's time zone (DST included)."""
    loc = _locale(locale)
    value = _in_zone(value, loc)
    return f"{format_date(value.date(), loc, style=style)} {format_time(value.time(), loc, seconds=seconds)}"


def parse_number(text: str, locale: Locale | str | None = None) -> int | float:
    """The number a person typed, by the locale's separators: `"1.234,5"` in `pt-BR` is `1234.5`. Spaces, a currency
    symbol and `%` are ignored. `ValueError` when it is not a number."""
    loc = _locale(locale)
    clean = text.strip().replace(" ", "").replace(" ", "").replace(" ", "")
    for junk in (loc.symbol, loc.currency, "%"):
        clean = clean.replace(junk, "")
    if loc.group.strip():
        clean = clean.replace(loc.group, "")
    clean = clean.replace(loc.decimal, ".")
    if not re.fullmatch(r"[+-]?(\d+\.?\d*|\.\d+)", clean):
        raise ValueError(f"not a number: {text!r}")
    return float(clean) if "." in clean else int(clean)
