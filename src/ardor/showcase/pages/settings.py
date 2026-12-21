"""The Settings page: preferences for the showcase itself (Themes and Shortcuts are floating, in `shell/`)."""

from __future__ import annotations

from ardor import Card, Column, Switch, ToggleGroup

from ..components import READING, DemoUi, intro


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
