"""The ColorPicker page."""

from __future__ import annotations

from ardor import Button, ColorPicker, Row, Text

from ...components import demo, page
from ...registry import docs
from .state import ChoiceState

SWATCHES = ("#ef4444", "#f59e0b", "#22c55e", "#3b82f6", "#8b5cf6")


def color_basic(s):
    yield ColorPicker(ChoiceState.color, label="Theme color")
    yield Text(f"Color: {s.choice.color}", muted=True, size="sm")


def color_swatches(s):
    with Row(gap=2, align="center"):
        for swatch in SWATCHES:
            yield Button(
                icon="check" if s.choice.brand == swatch else None,
                size="sm",
                on_click=ChoiceState.pick_swatch,
                value=swatch,
                css={"background": swatch, "color": "white", "border-color": swatch},
                tooltip=swatch,
                key=f"swatch-{swatch}",
            )
    yield ColorPicker(ChoiceState.brand, label="Or pick another", description=f"Brand: {s.choice.brand}")


def color_disabled(s):
    yield ColorPicker("#f59e0b", label="Fixed color", disabled=True)


@docs("choice", "ColorPicker")
def color_picker(s):
    yield page(
        "ColorPicker",
        "A `#rrggbb` color: a swatch that opens the system picker and a field to type the hex.",
        demo(color_basic, "Default", "Accepts `#rgb` and `#rrggbb`; the value is always lowercase `#rrggbb`."),
        demo(color_swatches, "With swatches", "Fixed buttons and the picker write to the same field.", width=20),
        demo(color_disabled, "Disabled"),
        props={
            "target": "A text field with the `#rrggbb` color.",
            "label": "Label above the picker.",
            "description": "Hint below.",
            "error": "Error message.",
            "on_change": "Handler that receives the color; replaces the automatic write.",
            "disabled": "Turns the picker off.",
        },
    )
