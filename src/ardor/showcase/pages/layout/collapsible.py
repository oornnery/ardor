"""The Collapsible page."""

from __future__ import annotations

from ardor import Collapsible, Icon, Row, Text

from ...components import demo, page
from ...registry import docs
from .state import LayoutState


def collapsible_basic(s):
    yield Collapsible(
        Text("Variable API_URL pointing to the staging server.", muted=True, size="sm"),
        Text("Variable DEBUG turned on.", muted=True, size="sm"),
        title="Environment variables", open=LayoutState.section, width="100%",
    )  # fmt: skip
    yield Text("Open" if s.layout.section else "Closed", muted=True, size="sm")


def collapsible_open():
    yield Collapsible(
        Row(Icon("check"), Text("Install dependencies"), gap=2),
        Row(Icon("check"), Text("Run the migrations"), gap=2),
        Row(Icon("loader"), Text("Start the server"), gap=2),
        title="3 steps", open=True, width="100%",
    )  # fmt: skip


@docs("layout", "Collapsible")
def collapsible_page(s):
    yield page(
        "Collapsible",
        "A section that opens and closes, using the browser native `<details>`.",
        demo(collapsible_basic, "Default", "`open` binds to a boolean state field.", width=32),
        demo(collapsible_open, "Starts open", "`open=True` unbound: the section opens and closes by itself.", width=32),
        props={
            "title": "The header text, which always shows.",
            "open": "Whether it starts open. Accepts a state field or a bool with `on_change`.",
            "on_change": "Handler that receives the new value; replaces the automatic write.",
        },
    )
