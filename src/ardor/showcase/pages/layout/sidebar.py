"""The Sidebar page."""

from __future__ import annotations

from ardor import (
    Column,
    Header,
    NavItem,
    Page,
    Row,
    Separator,
    Sidebar,
    SidebarFooter,
    SidebarGroup,
    SidebarTrigger,
    Text,
)

from ...components import FRAME, demo, page
from ...registry import docs
from .state import LayoutState


def sidebar_basic(s):
    with Row(height=72, width="100%", css=FRAME):
        with Sidebar(
            title="Ardor", subtitle="Pro plan", icon="layers",
            collapsed=s.layout.collapsed,
        ):  # fmt: skip
            with SidebarGroup("Platform"):
                yield NavItem(
                    "Inbox",
                    icon="inbox",
                    active=s.layout.nav == "Inbox",
                    on_click=LayoutState.pick_nav,
                    value="Inbox",
                )
                yield NavItem(
                    "Sent",
                    icon="send",
                    active=s.layout.nav == "Sent",
                    on_click=LayoutState.pick_nav,
                    value="Sent",
                )
                yield NavItem(
                    "Drafts",
                    icon="file-pen",
                    active=s.layout.nav == "Drafts",
                    on_click=LayoutState.pick_nav,
                    value="Drafts",
                )
            with SidebarFooter():
                yield NavItem(
                    "Settings",
                    icon="settings",
                    active=s.layout.nav == "Settings",
                    on_click=LayoutState.pick_nav,
                    value="Settings",
                )
        with Column(gap=0, grow=True):
            with Header():
                yield SidebarTrigger(LayoutState.collapsed)
                yield Separator(orientation="vertical", height=4)
                yield Text(s.layout.nav, weight="medium")
            with Page():
                yield Text("The page content next to the sidebar.", muted=True)


def sidebar_plain():
    with Row(height=52, width="100%", css=FRAME):
        with Sidebar(title="Notes"):
            yield NavItem("Today", icon="calendar", active=True)
            yield NavItem("Starred", icon="star")
            yield NavItem("Archived", icon="archive")
        with Page():
            yield Text("No groups or footer: just the items.", muted=True)


@docs("layout", "Sidebar")
def sidebar_doc(s):
    yield page(
        "Sidebar",
        "A collapsible sidebar, with logo, item groups and footer.",
        demo(
            sidebar_basic,
            "Full",
            "The `SidebarTrigger` sits in the page header; collapsed, the sidebar shows the logo and only icons. "
            "The `SidebarFooter` pins Settings to the bottom.",
            width=44,
        ),
        demo(sidebar_plain, "Simple", "Only `title` and the items.", width=44),
        props={
            "title": "The name next to the logo.",
            "subtitle": "A small line under the title (version, plan).",
            "icon": "Lucide icon of the logo, in a square of the primary color.",
            "collapsed": "Shows only the icons.",
        },
        also=("SidebarGroup", "SidebarFooter", "SidebarTrigger"),
    )
