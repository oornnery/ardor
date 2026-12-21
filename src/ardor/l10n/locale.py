"""`Locale`: language, region, currency, time zone, week start, separators, date order and clock.

```python
App(state, view, locale="pt-BR")                       # a preset
App(state, view, locale=Locale("en", currency="EUR"))  # the fields you pass; the rest from the language
```

Presets: `en` (the default), `en-US`, `en-GB`, `pt-BR`, `es`, `de`, `fr`. Any other language is built by passing
the fields. The text of the library itself is a separate thing: see `ardor.labels`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .names import CLOCK_12, CLOCK_12_S, CLOCK_24, CLOCK_24_S, EN, EN_MDY_STYLES, LANGS, SYMBOLS, Lang

DATE_ORDERS = {"iso": "{yyyy}-{mm}-{dd}", "dmy": "{dd}/{mm}/{yyyy}", "mdy": "{mm}/{dd}/{yyyy}"}
_CURRENCY = re.compile(r"[A-Z]{3}")


@dataclass(frozen=True, slots=True)
class Locale:
    """How numbers, money, dates and times look.

    `decimal` and `group` (separators) come from the language when left out. `date` is the order of the short date:
    `"iso"` (2026-12-21), `"dmy"` (21/12/2026, the default), `"mdy"`, or a pattern such as `"{dd}.{mm}.{yyyy}"`
    (fields `{d} {dd} {m} {mm} {mmm} {mmmm} {yyyy} {wd} {wwd}`). `week_start` is 0 (Monday) to 6 (Sunday); `None`
    leaves each component its own (Monday in `DataView`, Sunday in the calendars). `hour12` shows `3:05 PM`.
    `time_zone` is an IANA name (`"America/Sao_Paulo"`); `None` shows times as they come.
    """

    language: str = "en"
    region: str | None = None
    currency: str = "USD"
    time_zone: str | None = None
    week_start: int | None = None
    decimal: str = ""
    group: str = ""
    date: str = "dmy"
    hour12: bool = False

    def __post_init__(self) -> None:
        lang = self.names
        if not self.language.isalpha() or not self.language.islower():
            raise ValueError(f"language is a lowercase code such as 'en', got {self.language!r}")
        if not _CURRENCY.fullmatch(self.currency):
            raise ValueError(f"currency is a code such as 'USD', got {self.currency!r}")
        if self.week_start is not None and (isinstance(self.week_start, bool) or self.week_start not in range(7)):
            raise ValueError("week_start is a weekday from 0 (Monday) to 6 (Sunday)")
        if self.date not in DATE_ORDERS and "{" not in self.date:
            raise ValueError(f"date is {', '.join(DATE_ORDERS)} or a pattern like '{{dd}}.{{mm}}.{{yyyy}}'")
        if self.time_zone is not None:
            try:
                ZoneInfo(self.time_zone)
            except (ZoneInfoNotFoundError, ValueError) as exc:
                raise ValueError(f"unknown time zone {self.time_zone!r}") from exc
        object.__setattr__(self, "decimal", self.decimal or lang.decimal)
        object.__setattr__(self, "group", self.group or lang.group)

    @property
    def names(self) -> Lang:
        return LANGS.get(self.language, EN)

    @property
    def tag(self) -> str:
        return f"{self.language}-{self.region}" if self.region else self.language

    @property
    def symbol(self) -> str:
        return SYMBOLS.get(self.currency, self.currency)

    @property
    def first_day(self) -> int:
        """The first weekday of calendars as the page counts it (0 Sunday, 1 Monday ... 6 Saturday); Sunday when the
        locale leaves `week_start` open."""
        return 0 if self.week_start is None else (self.week_start + 1) % 7

    @property
    def zone(self) -> ZoneInfo | None:
        return ZoneInfo(self.time_zone) if self.time_zone else None

    def patterns(self) -> dict[str, str]:
        """Every pattern by name: `short`, `medium`, `long`, `month_year`, `day_month`, `full`, `time[_seconds]`."""
        styles = EN_MDY_STYLES if self.language == "en" and self.date == "mdy" else self.names.styles
        short = DATE_ORDERS.get(self.date, self.date)
        return {
            "short": short,
            **styles,
            "time": CLOCK_12 if self.hour12 else CLOCK_24,
            "time_seconds": CLOCK_12_S if self.hour12 else CLOCK_24_S,
        }

    def to_json(self) -> dict[str, Any]:
        """What the page gets: all it needs to format like Python, with no table of its own."""
        lang = self.names
        return {
            "tag": self.tag,
            "language": self.language,
            "currency": self.currency,
            "symbol": self.symbol,
            "symbols": SYMBOLS,
            "time_zone": self.time_zone,
            "week_start": self.week_start,
            "decimal": self.decimal,
            "group": self.group,
            "money_after": lang.money_after,
            "money_gap": lang.money_gap,
            "percent_gap": lang.percent_gap,
            "zero_is_one": lang.zero_is_one,
            "months": lang.months,
            "months_short": lang.months_short,
            "weekdays": lang.weekdays,
            "weekdays_short": lang.weekdays_short,
            "patterns": self.patterns(),
        }

    @classmethod
    def of(cls, tag: str | Locale) -> Locale:
        """A preset by name (`"pt-BR"`, `"en_us"`); a language alone (`"pt"`) is the language's main preset."""
        if isinstance(tag, Locale):
            return tag
        key = tag.strip().replace("_", "-").lower()
        found = _PRESETS.get(key) or _PRESETS.get(key.partition("-")[0])
        if found is None:
            raise ValueError(f"no preset {tag!r} ({', '.join(PRESETS)}); build one with Locale(language=..., ...)")
        return found


PRESETS: dict[str, Locale] = {
    "en": Locale(),
    "en-US": Locale("en", "US", "USD", week_start=6, date="mdy", hour12=True),
    "en-GB": Locale("en", "GB", "GBP", week_start=0),
    "pt-BR": Locale("pt", "BR", "BRL", week_start=6),
    "es": Locale("es", "ES", "EUR", week_start=0),
    "de": Locale("de", "DE", "EUR", week_start=0, date="{dd}.{mm}.{yyyy}"),
    "fr": Locale("fr", "FR", "EUR", week_start=0),
}
_PRESETS = {k.lower(): v for k, v in PRESETS.items()} | {"pt": PRESETS["pt-BR"]}
DEFAULT = PRESETS["en"]
