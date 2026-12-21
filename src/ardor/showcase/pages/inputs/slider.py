"""The Slider page."""

from __future__ import annotations

from ardor import Slider

from ...components import demo, page
from ...registry import docs
from .state import InputsState


def slider_basic(s):
    yield Slider(InputsState.volume, label="Volume", description=f"{s.inputs.volume}%")


def slider_range(s):
    low, high = s.inputs.span
    yield Slider(InputsState.span, label="Range", description=f"From {low} to {high}")


def slider_step(s):
    yield Slider(
        InputsState.temperature, min=16, max=30, step=0.5, label="Temperature", description=f"{s.inputs.temperature} °C"
    )


def slider_bubble(s):
    yield Slider(InputsState.level, label="Level", show_value=True)
    yield Slider(InputsState.bubble_span, label="Range", show_value=True)


def slider_vertical(s):
    yield Slider(InputsState.vertical, label="Vertical", orientation="vertical", show_value=True)


def slider_disabled(s):
    yield Slider(30, label="Locked", disabled=True)


@docs("inputs", "Slider")
def slider(s):
    yield page(
        "Slider",
        "A native slider. A value or a range: with a `(low, high)` tuple two thumbs appear.",
        demo(slider_basic, "Default", width=22),
        demo(slider_range, "Range", width=22),
        demo(slider_step, "Fractional step", width=22),
        demo(slider_bubble, "Value over the thumb", "Drag or focus: the value shows in a bubble.", width=22),
        demo(slider_vertical, "Vertical", "The minimum is at the bottom.", width=22),
        demo(slider_disabled, "Disabled", width=22),
        props={
            "target": "The field with the number, or the range tuple.",
            "min": "Smallest value.",
            "max": "Largest value.",
            "step": "Step; an integer returns `int`.",
            "label": "Label above.",
            "description": "Supporting text.",
            "show_value": "Shows the value in a bubble over the thumb, while dragging or focused.",
            "orientation": "`horizontal` (default) or `vertical`.",
            "on_change": "Handler that receives the value on each move.",
            "disabled": "Turns the slider off.",
        },
    )
