"""`RegionUi`: the language, currency, time zone, week start and clock of the showcase, bound to `set_locale`."""

from __future__ import annotations

import os
from dataclasses import replace

from ardor import Locale, State, set_locale

DEFAULT_REGION = "en"
REGIONS = (
    ("en", "English"),
    ("en-US", "English (US)"),
    ("en-GB", "English (UK)"),
    ("pt-BR", "Portuguese (Brazil)"),
    ("es", "Spanish"),
    ("de", "German"),
    ("fr", "French"),
)
CURRENCIES = ("USD", "EUR", "GBP", "BRL", "JPY")
ZONES = ("UTC", "America/Sao_Paulo", "America/New_York", "Europe/London", "Europe/Berlin", "Asia/Tokyo")
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
NOT_SET = ""  # "the preset's own value" for the currency, the zone and the week start
OVERRIDE = {"common.cancel": "Never mind", "common.ok": "Got it", "table.columns": "Fields"}  # for the labels demo


class RegionUi(State):
    region: str = DEFAULT_REGION
    currency: str = NOT_SET
    zone: str = NOT_SET
    week: str = NOT_SET
    clock: str = "24"
    override: bool = False

    def locale(self) -> Locale:
        """The preset of `region`, with each choice the user made over it."""
        base = Locale.of(self.region)
        return replace(
            base,
            currency=self.currency or base.currency,
            time_zone=self.zone or None,
            week_start=int(self.week) if self.week else base.week_start,
            hour12=self.clock == "12",
        )

    def apply(self) -> None:
        set_locale(self.locale(), OVERRIDE if self.override else None)

    def set_region(self, region: str) -> None:
        # a new language starts from its own currency, week and clock
        self.region, self.currency, self.week = region, NOT_SET, NOT_SET
        self.clock = "12" if Locale.of(region).hour12 else "24"
        self.apply()

    def set_currency(self, currency: str) -> None:
        self.currency = currency
        self.apply()

    def set_zone(self, zone: str) -> None:
        self.zone = zone
        self.apply()

    def set_week(self, week: str) -> None:
        self.week = week
        self.apply()

    def toggle_override(self) -> None:
        self.override = not self.override
        self.apply()

    def set_clock(self, clock: str) -> None:
        self.clock = clock
        self.apply()


def start_region() -> str:
    """The region the showcase opens in: `SHOWCASE_LOCALE` (for screenshots) or the default."""
    return os.environ.get("SHOWCASE_LOCALE") or DEFAULT_REGION
