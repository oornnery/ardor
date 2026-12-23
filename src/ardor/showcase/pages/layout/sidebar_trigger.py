"""The SidebarTrigger page."""

from __future__ import annotations

from ardor import Column, Header, NavItem, Page, Row, Separator, Sidebar, SidebarTrigger, Text

from ...components import FRAME, demo, page
from ...registry import docs
from .state import LayoutState


def sidebar_trigger_demo(s):
    with Row(height=60, width="100%", css=FRAME):
        with Sidebar(title="Ardor", icon="layers", collapsed=s.layout.collapsed):
            yield NavItem("Inbox", icon="inbox", active=True)
            yield NavItem("Sent", icon="send")
        with Column(gap=0, grow=True):
            with Header():
                yield SidebarTrigger(LayoutState.collapsed)
                yield Separator(orientation="vertical", height=4)
                yield Text("Inbox", weight="medium")
            with Page():
                yield Text("Click the button in the header.", muted=True)


@docs("layout", "SidebarTrigger")
def sidebar_trigger_doc(s):
    yield page(
        "SidebarTrigger",
        "A header button that collapses and expands the `Sidebar`, like the shadcn one.",
        demo(
            sidebar_trigger_demo,
            "In the header",
            "`SidebarTrigger(S.collapsed)` binds to the same field as `Sidebar(collapsed=...)`.",
            width=44,
        ),
        props={
            "collapsed": "The field (or value) that says whether the sidebar is collapsed.",
            "on_change": "Handler that receives the new value; replaces the write to the field.",
            "label": "Accessible name and tooltip of the button.",
            "text": "The word under the icon in a `BottomNav`.",
            "icon": "The icon (default `panel-left`).",
        },
    )
