"""The NavItem page."""

from __future__ import annotations

from ardor import Button, Column, DropdownMenu, MenuItem, NavAction, NavItem, Row, Sidebar, SidebarTrigger, Text

from ...components import FRAME, demo, page
from ...registry import docs
from .state import LayoutState


def navitem_active(s):
    with Column(gap=1, width=48):
        for label, icon in (("Inbox", "inbox"), ("Sent", "send"), ("Drafts", "file-pen")):
            yield NavItem(label, icon=icon, active=s.layout.nav == label, on_click=LayoutState.pick_nav, value=label)
    yield Text(f"Active item: {s.layout.nav}", muted=True, size="sm")


def navitem_plain():
    with Column(gap=1, width=48):
        yield NavItem("Overview", active=True)
        yield NavItem("Reports")
        yield NavItem("Integrations")


def navitem_badge(s):
    with Row(height=48, width="100%", css=FRAME):
        with Sidebar(title="Ardor", icon="layers", collapsed=s.layout.collapsed):
            yield NavItem("Messages", icon="mail", badge=s.layout.unread, active=True)
            yield NavItem("Updates", icon="bell", badge="new")
            yield NavItem("Archive", icon="archive")
        with Column(gap=2, grow=True, align="center", justify="center"):
            yield SidebarTrigger(LayoutState.collapsed)
            yield Button("Read one", variant="outline", size="sm", on_click=LayoutState.read_one)


def navitem_action(s):
    menu = DropdownMenu(
        trigger_icon="ellipsis",
        variant="ghost",
        size="sm",
        side="right",
        tooltip="More",
        items=[MenuItem("Mark as read", LayoutState.read_one, icon="check"), MenuItem("Archive", icon="archive")],
    )
    with Row(height=48, width="100%", css=FRAME):
        with Sidebar(title="Ardor", icon="layers"):
            yield NavAction(NavItem("Messages", icon="mail", badge=s.layout.unread, active=True), menu)
            yield NavItem("Archive", icon="archive")
        with Column(grow=True, align="center", justify="center"):
            yield Text(f"Unread: {s.layout.unread}", muted=True, size="sm")


@docs("layout", "NavItem")
def nav_item_page(s):
    yield page(
        "NavItem",
        "A navigation item of the sidebar. `active` marks where the user is.",
        demo(navitem_active, "With icon and click", "`on_click` receives the `value` of the item.", width=22),
        demo(navitem_plain, "Text only", width=22),
        demo(
            navitem_badge,
            "Badge",
            "Collapse the sidebar to see a dot on the icon. At 0 the badge goes away.",
        ),
        demo(
            navitem_action,
            "Row action",
            "`NavAction(item, action)` puts a `DropdownMenu` (or a `Button`) at the end of the row. It shows on hover "
            "and on focus, and stays while its menu is open.",
        ),
        props={
            "text": "The item label.",
            "icon": "Lucide icon before the text.",
            "active": "Marks the item as the current page.",
            "on_click": "Handler called on click.",
            "value": "What the handler receives.",
            "to": "A page of `App(pages=...)`: navigates and marks the active item by itself.",
            "badge": "A count or a short text at the right of the label; a dot on the icon when the sidebar is "
            'collapsed, and part of the accessible name. Hidden for `0`, `None` and `""`.',
        },
        also=("NavAction",),
    )
