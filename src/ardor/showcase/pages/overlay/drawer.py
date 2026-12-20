"""The Drawer page."""

from __future__ import annotations

from ardor import Button, Drawer, Slider, Switch, Text

from ...components import demo, page
from ...registry import docs
from .state import OverlayState


def drawer_basic(s):
    yield Button("Filters", icon="sliders-horizontal", variant="outline", on_click=OverlayState.open_drawer)
    yield Text(f"Up to ${s.overlay.price}" + (", in stock only" if s.overlay.stock else ""), muted=True, size="sm")
    with Drawer(open=OverlayState.drawer, title="Filters", description="Narrow the product list."):
        yield Switch(OverlayState.stock, "In stock only")
        yield Slider(OverlayState.price, min=10, max=200, label="Maximum price ($)")
        yield Button("Apply", variant="primary", on_click=OverlayState.apply_filters)


@docs("overlay", "Drawer")
def drawer(s):
    yield page(
        "Drawer",
        "A drawer that rises from the bottom edge, with the shadcn handle: the natural form of mobile panels.",
        demo(drawer_basic, "Default", "Closes with Esc, a backdrop click, dragging down or on apply."),
        props={
            "size": "Maximum height: sm, md (default), lg, xl or full.",
            "dismissable": "False: backdrop, Esc and dragging do not close it; only the buttons.",
            "content": "Width of the content column: sm, md (default), lg, xl or full.",
            "open": "A boolean state field: turns the drawer on and off.",
            "title": "Title.",
            "description": "Supporting text below the title.",
            "on_change": "Handler called on open or close.",
        },
    )
