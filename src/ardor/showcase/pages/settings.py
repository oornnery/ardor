"""The Settings page: preferences for the showcase itself (Themes and Shortcuts are floating, in `shell/`)."""

from __future__ import annotations

from ardor import Card, Column, Select, Switch, ToggleGroup

from ..components import CURRENCIES, NOT_SET, READING, REGIONS, WEEKDAYS, ZONES, DemoUi, RegionUi, intro


def settings(s):
    with Column(gap=8, css=READING, key="settings"):
        yield from intro("Settings", "Preferences for this showcase. They last until the window closes.")
        with Card(title="Demos", description="How the examples appear.", key="demos"):
            yield ToggleGroup(
                DemoUi.default_tab,
                [("preview", "Preview", "eye"), ("code", "Code", "code")],
                label="Starting tab of each demo",
                on_change=DemoUi.set_default_tab,
            )
            yield Switch(
                DemoUi.show_import,
                "Show the import line",
                description="The from ardor import ... line at the top of each page.",
            )
            yield Switch(
                DemoUi.show_props,
                "Show the props table",
                description="Name, type and default, read from the signature.",
            )
        with Card(
            title="Language and region",
            description="Language, number, money and date formats of the whole window.",
            key="region",
        ):
            yield Select(RegionUi.region, REGIONS, label="Language / region", on_change=RegionUi.set_region)
            yield Select(
                RegionUi.currency,
                [(NOT_SET, "Region default"), *((c, c) for c in CURRENCIES)],
                label="Currency",
                on_change=RegionUi.set_currency,
            )
            yield Select(
                RegionUi.zone,
                [(NOT_SET, "As the dates come"), *((z, z) for z in ZONES)],
                label="Time zone",
                on_change=RegionUi.set_zone,
            )
            yield Select(
                RegionUi.week,
                [(NOT_SET, "Region default"), *((str(i), d) for i, d in enumerate(WEEKDAYS))],
                label="Week starts on",
                on_change=RegionUi.set_week,
            )
            yield ToggleGroup(
                RegionUi.clock,
                [("24", "24 h"), ("12", "12 h")],
                label="Clock",
                on_change=RegionUi.set_clock,
            )
