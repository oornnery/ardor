"""The layout of the app: sidebar, header and status bar around the current page."""

from __future__ import annotations

from ardor import Column, Outlet, Page, Row

from ..pages.embeds.code_editor_demo import follow_page
from ..state import Showcase
from .header import header
from .panels import about_dialog, palette, shortcuts_dialog
from .sidebar import sidebar
from .status import status


def shell(s: Showcase):
    follow_page()
    with Column(gap=0, grow=True):
        with Row(gap=0, grow=True, align="stretch"):
            yield sidebar(s)
            with Column(gap=0, grow=True):
                yield header(s)
                with Page(pad=8):
                    yield Outlet()
        yield status(s)
    yield shortcuts_dialog(s)
    yield about_dialog(s)
    yield palette(s)
