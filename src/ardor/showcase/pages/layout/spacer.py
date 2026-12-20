"""The Spacer page."""

from __future__ import annotations

from ardor import Button, Column, Row, Spacer, Text

from ...components import demo, page
from ...registry import docs
from .state import LayoutState


def spacer_basic(s):
    with Row(width="100%"):
        yield Text("ardor", weight="semibold")
        yield Spacer()
        yield Button("Sign in", variant="ghost", size="sm", on_click=LayoutState.notify, value="Signing in")
        yield Button("Create account", size="sm", on_click=LayoutState.notify, value="Account created")


def spacer_column():
    with Column(height=40, width="100%"):
        yield Text("Order summary", weight="medium")
        yield Text("3 items · free shipping", muted=True, size="sm")
        yield Spacer()
        yield Button("Check out", variant="primary")


@docs("layout", "Spacer")
def spacer_page(s):
    yield page(
        "Spacer",
        "Takes all the free space and pushes what comes after to the end of the row or column.",
        demo(
            spacer_basic,
            "In a row",
            "What comes before the `Spacer` stays on the left; what comes after, on the right.",
            width=30,
        ),
        demo(spacer_column, "In a column", "In a column with a height, the button goes to the bottom.", width=22),
        props={"grow": "Spacer already grows by itself; `grow` applies to the other components."},
    )
