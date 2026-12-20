"""The Toolbar page."""

from __future__ import annotations

from ardor import Button, Separator, Toggle, ToggleGroup, Toolbar

from ...components import demo, page
from ...registry import docs
from .state import LayoutState


def toolbar_basic(s):
    with Toolbar(label="Formatting"):
        yield Toggle(LayoutState.bold, icon="bold", tooltip="Bold")
        yield Toggle(LayoutState.italic, icon="italic", tooltip="Italic")
        yield Separator()
        yield Button(icon="link", variant="ghost", size="sm", tooltip="Link")
        yield Button(icon="image", variant="ghost", size="sm", tooltip="Image")


def toolbar_group():
    with Toolbar(label="Alignment"):
        yield ToggleGroup(
            LayoutState.align,
            [
                ("left", "Left", "align-left"),
                ("center", "Center", "align-center"),
                ("right", "Right", "align-right"),
            ],
        )
        yield Separator()
        yield Button("Save", size="sm")


@docs("layout", "Toolbar")
def toolbar_page(s):
    yield page(
        "Toolbar",
        "A row of actions for an editor or list. Arrows move between buttons; separators divide the groups.",
        demo(toolbar_basic, "Default", "Buttons, toggles and `Separator()` between groups."),
        demo(toolbar_group, "With group", "A `ToggleGroup` and a button in the same bar."),
        props={"label": "Name of the bar for screen readers."},
    )
