"""The navigation sidebar: pages grouped, and the signed-in user with a quit button."""

from __future__ import annotations

from ardor import Button, NavItem, Sidebar, SidebarFooter, SidebarGroup

from ..data import USER
from ..screens import NAV, SCREENS
from ..state import Admin
from .person_item import person_item


def sidebar(s: Admin):
    with Sidebar(
        title="Aurora",
        subtitle="Store admin",
        icon="store",
        collapsed=s.collapsed,
    ):
        for group, pages in NAV:
            with SidebarGroup(group, key=group):
                for page in pages:
                    yield NavItem(SCREENS[page].title, icon=SCREENS[page].icon, to=page)
        with SidebarFooter():
            yield person_item(
                USER[0],
                USER[1],
                size="sm",
                actions=[Button(icon="log-out", variant="ghost", size="sm", tooltip="Quit", on_click=Admin.ask_quit)],
            )
