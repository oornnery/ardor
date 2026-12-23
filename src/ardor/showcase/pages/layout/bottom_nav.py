"""The BottomNav page."""

from __future__ import annotations

from ardor import (
    AppShell,
    BottomNav,
    Column,
    Fab,
    Header,
    Item,
    ItemGroup,
    NavItem,
    Page,
    Row,
    Sidebar,
    SidebarInset,
    SidebarTrigger,
    Text,
)

from ...components import FRAME, PHONE, demo, page
from ...registry import docs
from .state import LayoutState

MAIN = (("Inbox", "inbox"), ("Sent", "send"), ("Drafts", "file-pen"))


def bottom_nav_basic(s):
    with Column(gap=0, align="stretch", css=PHONE | {"margin": "0 auto"}), AppShell():
        with SidebarInset():
            with Header():
                yield Text(s.layout.nav, weight="medium")
            with Page(pad=2), ItemGroup():
                yield Item(title="Quarterly report", description="Ann Smith", icon="file-text")
                yield Item(title="Invoice 1042", description="Billing", icon="receipt")
                yield Item(title="Trip to Lisbon", description="Ben Costa", icon="plane")
            yield Fab(icon="pencil", label="Write", on_click=LayoutState.notify, value="New message")
        with BottomNav():
            for name, icon in MAIN:
                yield NavItem(
                    name,
                    icon=icon,
                    active=s.layout.nav == name,
                    badge=s.layout.unread or None if name == "Inbox" else None,
                    on_click=LayoutState.pick_nav,
                    value=name,
                    key=name,
                )


def bottom_nav_shell(s):
    with Row(height=88, width="100%", align="stretch", css=FRAME), AppShell():
        with Sidebar(title="Mail", icon="mail", collapsed=s.layout.collapsed):
            for name, icon in (*MAIN, ("Archived", "archive"), ("Trash", "trash-2")):
                yield NavItem(
                    name, icon=icon, active=s.layout.nav == name, on_click=LayoutState.pick_nav, value=name, key=name
                )
        with SidebarInset():
            with Header():
                yield SidebarTrigger(LayoutState.collapsed)
                yield Text(s.layout.nav, weight="medium")
            with Page():
                yield Text("Make the window narrow: the main pages go to the bottom.", muted=True)
        with BottomNav():
            for name, icon in MAIN:
                yield NavItem(
                    name, icon=icon, active=s.layout.nav == name, on_click=LayoutState.pick_nav, value=name, key=name
                )
            yield SidebarTrigger(LayoutState.collapsed, text="More", icon="menu")


@docs("layout", "BottomNav")
def bottom_nav_page(s):
    yield page(
        "BottomNav",
        "The main pages at the bottom of an `AppShell`, where the thumb reaches. Shown only when the shell is narrow.",
        demo(bottom_nav_basic, "On a phone", "The badge sits on the icon and the `Fab` stays above the bar.", width=28),
        demo(
            bottom_nav_shell,
            "With a sidebar",
            "The same app wide: the `Sidebar` shows and the bar does not. A `SidebarTrigger(text=)` in the bar opens "
            "the other pages as a drawer.",
            width=56,
        ),
        props={
            "*children": "From two to five: `NavItem`, and at most one `SidebarTrigger`.",
            "label": "Accessible name of the bar.",
        },
        also=("AppShell", "SidebarTrigger", "Fab"),
    )
