"""The Number page."""

from __future__ import annotations

from ardor import Number, Text

from ...components import demo, page
from ...registry import docs
from .state import InputsState


def number_basic(s):
    yield Number(InputsState.qty, min=1, max=10, label="Quantity")
    yield Text(f"Total: ${s.inputs.qty * 29:.2f}", muted=True, size="sm")


def number_step(s):
    yield Number(InputsState.price, min=0, step=0.5, label="Price ($)", description="Half-dollar step.")


def number_size(s):
    yield Number(InputsState.qty, min=1, max=10, size="sm")
    yield Number(InputsState.qty, min=1, max=10, size="lg")


def number_disabled(s):
    yield Number(3, label="Seats", disabled=True)


@docs("inputs", "Number")
def number(s):
    yield page(
        "Number",
        "A number with minimum, maximum and step. An integer step returns `int`, a fractional one returns `float`.",
        demo(
            number_basic,
            "Default",
            "A value outside `min` and `max` is rejected before it reaches the state.",
            width=18,
        ),
        demo(number_step, "Fractional step", width=18),
        demo(number_size, "Sizes", "`size` is `sm`, `md` or `lg`, like `Input`.", width=18),
        demo(number_disabled, "Disabled", width=18),
        props={
            "target": "A numeric field of the state.",
            "min": "Smallest accepted value.",
            "max": "Largest accepted value.",
            "step": "Arrow step; an integer returns `int`.",
            "size": "`sm`, `md` (default) or `lg`: the heights of `Button`.",
            "label": "Label above the field.",
            "description": "Hint below.",
            "error": "Error message.",
            "disabled": "Turns the field off.",
        },
    )
