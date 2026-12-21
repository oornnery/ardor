"""The Resizable page."""

from __future__ import annotations

from ardor import Page, Resizable, Slider, Text

from ...components import FRAME, demo, page
from ...registry import docs
from .state import LayoutState


def resizable_basic(s):
    with Resizable(sizes=LayoutState.sizes, minimum=15, with_handle=True, height=36, width="100%", css=FRAME):
        with Page():
            yield Text("Files", weight="medium")
        with Page():
            yield Text("Editor", weight="medium")
        with Page():
            yield Text("Outline", weight="medium")
    yield Text("Sizes: " + " · ".join(f"{n:.0f}%" for n in s.layout.sizes), muted=True, size="sm")


def resizable_vertical(s):
    with Resizable(
        sizes=LayoutState.vsizes, orientation="vertical", with_handle=True, height=44, width="100%", css=FRAME
    ):
        with Page():
            yield Text("Code", weight="medium")
        with Page():
            yield Text("Output", weight="medium")


def resizable_plain():
    with Resizable(sizes=(30, 70), minimum=20, height=28, width="100%", css=FRAME):
        with Page():
            yield Text("Menu", weight="medium")
        with Page():
            yield Text("Content", weight="medium")


def resizable_stack(s):
    yield Slider(LayoutState.stack_at, min=20, max=60, label=f"Stacks below {s.layout.stack_at:g}rem")
    with Resizable(
        sizes=(30, 70), minimum=20, stack_below=f"{s.layout.stack_at:g}rem", height=40, width="100%", css=FRAME
    ):
        with Page():
            yield Text("Menu", weight="medium")
        with Page():
            yield Text("Content", weight="medium")
    yield Text("The stage is 44rem wide: above the limit side by side, below it stacked.", muted=True, size="sm")


@docs("layout", "Resizable")
def resizable_doc(s):
    yield page(
        "Resizable",
        "Two or more panels with draggable dividers. Arrows move the focused divider; Shift moves it more.",
        demo(
            resizable_basic,
            "Three panels",
            "`sizes` are percentages that add up to 100 and bind to the state.",
            width=44,
        ),
        demo(resizable_vertical, "Vertical", '`orientation="vertical"` stacks the panels.', width=44),
        demo(resizable_plain, "No handle", "Without `with_handle` the divider is just a thin line.", width=44),
        demo(
            resizable_stack,
            "Stacks on a narrow screen",
            "`stack_below` removes the divider and stacks the panels.",
            width=44,
        ),
        props={
            "sizes": "Panel percentages (add up to 100). Accepts a state field.",
            "minimum": "Minimum percentage of each panel: a number or a list.",
            "orientation": "`horizontal` (default) or `vertical`.",
            "with_handle": "Shows a handle on the divider.",
            "on_change": "Handler that receives the sizes when the divider is released.",
            "stack_below": (
                'Width (px, or CSS like `"40rem"`) below which the panels stack and the divider disappears; '
                "horizontal only."
            ),
        },
    )
