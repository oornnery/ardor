"""The frame of the app: menubar, sidebar and status bar around a panel with the header and the current page."""

from __future__ import annotations

from ardor import AppShell, BottomNav, NavItem, Outlet, Page, SidebarInset, SidebarTrigger

from ..commands import COMMANDS
from ..components.style import ROOMY
from ..pages.embeds.code_editor_demo import follow_page
from ..state import Showcase
from .header import header
from .menubar import menubar
from .panels import about_dialog, palette, shortcuts_dialog
from .sidebar import sidebar
from .status import status


def shell(s: Showcase):
    follow_page()
    with AppShell():
        yield menubar(s)
        yield sidebar(s)
        with SidebarInset():
            yield header(s)
            with Page(pad=ROOMY):
                yield Outlet()
        yield status(s)
        with BottomNav():
            yield NavItem("Home", icon="house", to="home")
            yield NavItem("Search", icon="search", on_click=COMMANDS["palette"].handler)
            yield NavItem("Settings", icon="settings", to="settings")
            yield SidebarTrigger(Showcase.collapsed, text="Components", icon="layers")
    yield shortcuts_dialog(s)
    yield about_dialog(s)
    yield palette(s)
