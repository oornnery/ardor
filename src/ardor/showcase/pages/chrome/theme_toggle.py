"""The ThemeToggle page."""

from __future__ import annotations

from ardor import Badge, Row, Text, ThemeToggle

from ...components import demo, page, set_app_mode
from ...registry import docs


def theme_basic(s):
    with Row(gap=3, align="center"):
        yield ThemeToggle(on_change=set_app_mode)
        yield Text("Switches the theme of the whole app, light or dark.", muted=True, size="sm")


def theme_field(s):
    with Row(gap=3, align="center"):
        yield ThemeToggle(on_change=set_app_mode)
        yield Badge("Dark" if s.look.mode == "dark" else "Light", tone="secondary")


@docs("chrome", "ThemeToggle")
def theme_toggle(s):
    yield page(
        "ThemeToggle",
        "The moon (or sun) in the header that switches between light and dark, as in the shadcn templates.",
        demo(
            theme_basic,
            "Default",
            '`ThemeToggle()` already calls `set_theme` by itself. Here `.on("change", ...)` swaps that for a handler'
            " that also writes the state `Look`: so Ctrl+D and the appearance panel stay in sync.",
        ),
        demo(theme_field, "Reading the theme from the state", "The same handler leaves the theme in `s.look.mode`."),
        props={"target": "A boolean field that gets `True` in the dark theme. Optional."},
    )
