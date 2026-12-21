"""The frame around every page: sidebar, header, status bar and the overlays (sheet, dialog, palette)."""

from __future__ import annotations

from ardor import (
    Badge,
    Breadcrumb,
    Button,
    Column,
    Header,
    Outlet,
    Page,
    PageHeader,
    Row,
    SearchButton,
    Separator,
    SidebarTrigger,
    Spacer,
    StatusBar,
    Text,
    ThemeToggle,
    current_page,
)

from .components.command_palette import command_palette
from .components.customer_dialog import customer_dialog
from .components.order_sheet import order_sheet
from .components.sidebar import sidebar
from .screens import SCREENS
from .state import Admin


def shell(s: Admin):
    page = current_page()
    screen = SCREENS[page]
    with Column(gap=0, grow=True):
        with Row(gap=0, grow=True, align="stretch"):
            yield sidebar(s)
            with Page(gap=5):
                with Header():
                    yield SidebarTrigger(Admin.collapsed)
                    yield Separator(orientation="vertical", height=4)
                    yield Breadcrumb([("Aurora", "overview"), (screen.title, page)], to=True)
                    yield Spacer()
                    yield SearchButton("Search...")
                    yield ThemeToggle(Admin.dark)
                with PageHeader(screen.title, description=screen.description, key=f"head-{page}"):
                    if page == "customers":
                        yield Button("New customer", icon="user-plus", variant="primary", on_click=Admin.open_new)
                yield Outlet()
        with StatusBar():
            yield Text(f"{len(s.orders):,} orders", size="xs", muted=True)
            yield Spacer()
            yield Badge("Store online", tone="outline", dot="success")
    yield order_sheet(s)
    yield customer_dialog(s)
    yield command_palette(s)
