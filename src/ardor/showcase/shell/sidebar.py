"""The sidebar: the fixed pages, one section per group and the secondary links at the end."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

from ardor import MenuSeparator, NavItem, Sidebar, SidebarFooter, SidebarGroup, current_page

from ..commands import COMMANDS, item
from ..registry import DOCS, FIXED, GROUPS, ordered
from ..state import Showcase

try:
    VERSION = version("pyardor")
except PackageNotFoundError:  # running from source, not installed
    VERSION = "dev"


def sidebar(s: Showcase):
    with Sidebar(
        title="ardor",
        subtitle=f"showcase · v{VERSION}",
        icon="flame",
        collapsed=s.collapsed,
        menu=[item("settings"), item("shortcuts"), MenuSeparator(), item("github"), item("about")],
    ):
        with SidebarGroup("General", key="fixed"):
            slug, (title, icon) = next(iter(FIXED.items()))
            yield NavItem(title, icon=icon, to=slug, key=slug)
        for group in GROUPS.values():
            docs = ordered(group.key)
            if not docs:
                continue
            with SidebarGroup(group.title, key=group.key):
                if s.collapsed:  # icons only: one per group, leading to its first page
                    here = DOCS.get(current_page())
                    yield NavItem(
                        group.title, icon=group.icon, to=docs[0].slug, active=bool(here and here.group == group.key)
                    )
                    continue
                for d in docs:
                    yield NavItem(d.name, to=d.slug, key=d.slug)
        with SidebarFooter():  # secondary navigation, pinned to the end (as in shadcn)
            shortcuts = COMMANDS["shortcuts"]
            yield NavItem("Shortcuts", icon=shortcuts.icon, on_click=shortcuts.handler, key="shortcuts")
            yield NavItem(FIXED["settings"][0], icon=FIXED["settings"][1], to="settings", key="settings")
