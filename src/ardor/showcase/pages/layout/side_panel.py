"""The SidePanel page."""

from __future__ import annotations

from ardor import Page, Row, SidePanel, Text

from ...components import FRAME, demo, page
from ...registry import docs
from .state import LayoutState


def sidepanel_basic(s):
    with Row(height=28, width="100%", css=FRAME):
        yield SidePanel(Page(Text("Menu", weight="medium")), size=LayoutState.side_w, minimum=140, maximum=360)
        with Page():
            yield Text("Content: does not resize along with the panel.", muted=True, size="sm")
    yield Text(f"Width: {s.layout.side_w}px", muted=True, size="sm")


def sidepanel_right(s):
    with Row(height=24, width="100%", css=FRAME):
        with Page():
            yield Text("Content", muted=True, size="sm")
        yield SidePanel(Page(Text("Details", weight="medium")), size=200, minimum=120, maximum=320, side="right")


@docs("layout", "SidePanel")
def sidepanel_doc(s):
    yield page(
        "SidePanel",
        "A side panel with a drag handle: only it changes width, without wrapping the page in a `Resizable`.",
        demo(
            sidepanel_basic,
            "Default",
            "`size` binds to a field in px; it writes when the handle is released or the keyboard is used.",
            width=44,
        ),
        demo(sidepanel_right, "On the right", '`side="right"` puts the handle on the left edge.', width=44),
        props={
            "size": "Width in px (default 280). Accepts a state field.",
            "minimum": "Minimum width in px (default 160).",
            "maximum": "Maximum width in px (default 480).",
            "side": "`left` (default) or `right`: the side of the page the panel sits on.",
            "on_change": "Handler that receives the width (px) when the handle is released; "
            "replaces the automatic write.",
        },
    )
