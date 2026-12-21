"""The Popover page."""

from __future__ import annotations

from ardor import Card, Column, Popover, Slider, Text

from ...components import demo, page
from ...registry import docs
from .state import OverlayState


def popover_basic(s):
    with Column(align="center", gap=3, width="100%"):
        with Popover(trigger_text="Dimensions"):
            yield Text("Layer size", weight="medium")
            yield Slider(OverlayState.width, min=10, max=100, label=f"Width: {s.overlay.width}%")
        with Card(width=f"{s.overlay.width}%"):
            yield Text(f"Layer at {s.overlay.width}% of the width", muted=True, size="sm")


def popover_icon(s):
    with Popover(trigger_icon="info"):
        yield Text("Tip", weight="medium")
        yield Text("The popover closes with Esc or when you click outside it.", muted=True, size="sm")


@docs("overlay", "Popover")
def popover(s):
    yield page(
        "Popover",
        "A box attached to the trigger that opens on click. It fits any content, even fields.",
        demo(popover_basic, "Default", "The children are the content of the box."),
        demo(popover_icon, "Icon-only trigger"),
        props={
            "trigger_text": "The trigger button text.",
            "trigger_icon": "Lucide icon of the trigger (with or without text).",
        },
    )
