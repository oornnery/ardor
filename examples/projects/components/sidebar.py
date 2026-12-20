"""The navigation sidebar: the pages and who is on the project."""

from __future__ import annotations

from ardor import Avatar, AvatarGroup, NavItem, Sidebar, SidebarFooter

from ..screens import SCREENS
from ..state import Projects


def sidebar(s: Projects):
    with Sidebar(title="Pillar", subtitle="Online store", icon="layers", collapsed=s.collapsed, key="nav"):
        for page, (title, icon, _) in SCREENS.items():
            yield NavItem(title, icon=icon, to=page)
        with SidebarFooter():
            yield AvatarGroup(*(Avatar(name=n) for n in s.members), max=3, size="sm")
