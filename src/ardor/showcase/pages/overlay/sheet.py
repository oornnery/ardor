"""The Sheet page."""

from __future__ import annotations

from ardor import Button, Row, Sheet, Switch, Text

from ...components import demo, page
from ...registry import docs
from .state import OverlayState

SIDES = (("left", "Left", "panel-left"), ("top", "Top", "panel-top"), ("right", "Right", "panel-right"))


def sheet_sides(s):
    with Row(gap=2, wrap=True, justify="center"):
        for side, label, icon in SIDES:
            yield Button(label, icon=icon, variant="outline", on_click=OverlayState.open_sheet, value=side, key=side)
    yield Text(f"Email notices: {'on' if s.overlay.notify else 'off'}", muted=True, size="sm")
    with Sheet(
        open=OverlayState.sheet,
        side=s.overlay.side,
        title="Notifications",
        description="Choose what reaches you.",
    ):
        yield Switch(OverlayState.notify, "Email notices", description="One digest per day.")
        yield Button("Save", variant="primary", on_click=OverlayState.save_sheet)


def sheet_size(s):
    with Row(gap=2, wrap=True, justify="center"):
        for size in ("sm", "md", "lg", "xl", "full"):
            yield Button(size, variant="outline", on_click=OverlayState.open_panel, value=size, key=size)
        yield Button("No outside close", variant="outline", on_click=OverlayState.open_lock_sheet)
    with Sheet(open=OverlayState.panel, size=s.overlay.panel_size, title=f"Panel {s.overlay.panel_size}"):
        yield Text("The width changes with `size`.", muted=True)
    with Sheet(
        open=OverlayState.lock_sheet,
        dismissable=False,
        title="Finish before leaving",
        description="Clicking outside and Esc do not close it.",
    ):
        yield Button("Finish", variant="primary", on_click=OverlayState.close_lock_sheet)


@docs("overlay", "Sheet")
def sheet(s):
    yield page(
        "Sheet",
        "A panel that slides from an edge of the window, for details and settings without leaving the screen.",
        demo(sheet_sides, "Sides", '`side` takes `"right"` (default), `"left"`, `"top"` and `"bottom"`.'),
        demo(sheet_size, "Sizes", "`size` changes the width; `dismissable=False` lets only the buttons close it."),
        props={
            "size": "Width (height for `top`/`bottom`): `sm`, `md` (default), `lg`, `xl` or `full`.",
            "dismissable": "`False` stops closing by backdrop click and Esc; only the buttons close. Default `True`.",
            "open": "A boolean state field: turns the panel on and off.",
            "side": "The edge the panel comes from.",
            "title": "Panel title.",
            "description": "Supporting text below the title.",
            "on_change": "Handler called on open or close.",
        },
    )
