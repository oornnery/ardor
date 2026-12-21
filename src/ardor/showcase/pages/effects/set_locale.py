"""The set_locale page: formatters side by side and the labels override."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from ardor import (
    Alert,
    Button,
    Column,
    Locale,
    Row,
    Table,
    TableColumn,
    Text,
    format_datetime,
    format_money,
    format_number,
    format_percent,
    label_keys,
    t,
)
from ardor.l10n import PRESETS

from ...components import RegionUi, demo, page
from ...registry import docs

NUMBER = 1234567.891
MONEY = 1234.5
RATIO = 45.67  # percent units, like `format_percent(12.5)` = "12.5%"
MOMENT = datetime(2026, 12, 21, 15, 5, tzinfo=ZoneInfo("UTC"))
COLUMNS = [
    TableColumn("tag", "Preset", width=110),
    TableColumn("number", "Number", align="right"),
    TableColumn("money", "Money", align="right"),
    TableColumn("percent", "Percent", align="right"),
    TableColumn("when", "Date and time", width=170),
]


def _row(locale: Locale) -> dict[str, str]:
    return {
        "tag": locale.tag,
        "number": format_number(NUMBER, locale, digits=2),
        "money": format_money(MONEY, locale),
        "percent": format_percent(RATIO, locale),
        "when": format_datetime(MOMENT, locale),
    }


def presets_side_by_side(s):
    yield Table([_row(loc) for loc in PRESETS.values()], columns=COLUMNS, fit=True, key="presets")


def zones(s):
    base = Locale.of("en-GB")
    with Column(gap=1):
        for zone in ("UTC", "America/Sao_Paulo", "Asia/Tokyo"):
            at = format_datetime(MOMENT, Locale(language="en", date=base.date, time_zone=zone))
            yield Text(f"{zone}: {at}", size="sm")


def labels_override(s):
    with Row(gap=3, align="center"):
        yield Button(
            "Back to the defaults" if s.region.override else "Override three labels",
            variant="outline",
            on_click=RegionUi.toggle_override,
        )
        yield Button(t("common.cancel"), variant="ghost")
        yield Text(f"{len(label_keys())} label keys", muted=True, size="sm")
    if s.region.override:
        yield Alert(
            title="labels=",
            description="Cancel, OK and the table's Columns menu now read from the override.",
        )


@docs("effects", "set_locale")
def set_locale_page(s):
    yield page(
        "set_locale",
        "Changes the language and the number, money and date formats of the whole window. "
        "`App(locale=, labels=)` sets them at the start.",
        demo(presets_side_by_side, "Presets side by side", "The same values through `format_*`, one preset each."),
        demo(zones, "Time zones", "An aware `datetime` shows in the zone of the locale; Settings has a selector."),
        demo(
            labels_override,
            "Labels",
            "`labels={key: text}` overrides a text of the library; `label_keys()` lists them.",
        ),
        props={
            "locale": 'A `Locale`, or a preset tag such as `"pt-BR"`.',
            "labels": "Texts that replace the built-in ones, by key; an unknown key raises `ValueError`.",
        },
    )
