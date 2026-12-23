"""The AppShell page."""

from __future__ import annotations

from ardor import (
    AppShell,
    Button,
    Header,
    Menubar,
    MenubarMenu,
    MenuItem,
    NavItem,
    Page,
    Row,
    SearchButton,
    Separator,
    Sidebar,
    SidebarGroup,
    SidebarInset,
    SidebarTrigger,
    Spacer,
    StatusBar,
    Text,
)

from ...components import FRAME, demo, page
from ...registry import docs
from .state import LayoutState


def app_shell_full(s):
    with Row(height=88, width="100%", align="stretch", css=FRAME), AppShell():
        yield Menubar(
            MenubarMenu("File", [MenuItem("New order", icon="plus", shortcut="Ctrl+N")]),
            MenubarMenu("View", [MenuItem("Toggle the sidebar", LayoutState.toggle_collapsed)]),
            MenubarMenu("Help", [MenuItem("About", icon="info")]),
        )
        with Sidebar(
            title="Orders", subtitle="v1.4.0", icon="box", collapsed=s.layout.collapsed,
            menu=[MenuItem("Settings", icon="settings"), MenuItem("About", icon="info")],
        ), SidebarGroup("Platform"):  # fmt: skip
            for name, icon in (("Inbox", "inbox"), ("Sent", "send"), ("Drafts", "file-pen")):
                yield NavItem(
                    name, icon=icon, active=s.layout.nav == name, on_click=LayoutState.pick_nav, value=name, key=name
                )
        with SidebarInset():
            with Header():
                yield SidebarTrigger(LayoutState.collapsed)
                yield Separator(orientation="vertical", height=4)
                yield Button(icon="arrow-left", variant="ghost", size="sm", tooltip="Back")
                yield Button(icon="arrow-right", variant="ghost", size="sm", tooltip="Forward")
                yield Text(s.layout.nav, weight="medium")
                yield Spacer()
                yield SearchButton("Search...")
            with Page():
                yield Text("The page scrolls inside the panel.", muted=True)
        with StatusBar():
            yield Text("3 orders open")
            yield Spacer()
            yield Text("Synced")


def app_shell_small():
    with Row(height=52, width="100%", align="stretch", css=FRAME), AppShell():
        with Sidebar(title="Notes", icon="notebook"):
            yield NavItem("Today", icon="calendar", active=True)
            yield NavItem("Archived", icon="archive")
        with SidebarInset(), Page():
            yield Text("Without bars, the panel keeps the same margin on every side.", muted=True)


@docs("layout", "AppShell")
def app_shell_page(s):
    yield page(
        "AppShell",
        "The frame of an app: bars and sidebar on one background, the content in a rounded panel.",
        demo(
            app_shell_full,
            "Full",
            "Each child finds its place by what it is: no rows or columns to nest. This showcase uses the same frame.",
            width=56,
        ),
        demo(app_shell_small, "Sidebar and panel", "The menu and status bars are optional.", width=44),
        props={},
        also=("SidebarInset", "Sidebar"),
    )
