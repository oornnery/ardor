"""The frame of the app: menubar, sidebar and status bar around a panel with the header and the current page."""

from __future__ import annotations

from ardor import AppShell, Outlet, Page, SidebarInset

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
            with Page(pad=8):
                yield Outlet()
        yield status(s)
    yield shortcuts_dialog(s)
    yield about_dialog(s)
    yield palette(s)
