"""The set_theme page."""

from __future__ import annotations

from ardor import Button, Row

from ...components import demo, page, set_app_mode
from ...registry import docs

MODES = (("light", "Light", "sun"), ("dark", "Dark", "moon"), ("system", "System", "monitor"))


def theme_modes(s):
    with Row(gap=2):
        for mode, label, icon in MODES:
            yield Button(label, icon=icon, variant="outline", on_click=set_app_mode, value=mode, key=mode)


@docs("effects", "set_theme")
def set_theme_page(s):
    yield page(
        "set_theme",
        "Light, dark, or the system one, which follows when the system changes.",
        demo(theme_modes, "Default", "Changes the whole showcase at once."),
        props={"mode": "`light`, `dark` or `system`."},
    )
