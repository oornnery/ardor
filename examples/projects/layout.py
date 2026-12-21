"""The frame around every page: sidebar, header, status bar and the overlays (drawer, tour)."""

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
    Separator,
    SidebarTrigger,
    Spacer,
    StatusBar,
    Text,
    ThemeToggle,
    current_page,
)

from .components.sidebar import sidebar
from .components.task_drawer import task_drawer
from .components.tour import tour
from .screens import SCREENS
from .state import Projects


def shell(s: Projects):
    page = current_page()
    title, _, description = SCREENS[page]
    with Column(gap=0, grow=True):
        with Row(gap=0, grow=True, align="stretch"):
            yield sidebar(s)
            with Page(gap=5):
                with Header():
                    yield SidebarTrigger(Projects.collapsed)
                    yield Separator(orientation="vertical", height=4)
                    yield Breadcrumb([("Pillar", "board"), (title, page)], to=True)
                    yield Spacer()
                    yield Button(
                        "Tour", icon="circle-help", variant="ghost", on_click=Projects.open_tour, key="tour-button"
                    )
                    yield ThemeToggle(Projects.dark, key="theme")
                with PageHeader(title, description=description, key=f"head-{page}"):
                    yield Button("New task", icon="plus", on_click=Projects.set_drawer, value=True, key="new-task")
                yield Outlet()
        with StatusBar():
            yield Text(f"{len(s.tasks)} tasks · {len(s.members)} people", size="xs", muted=True)
            yield Spacer()
            yield Badge(f"{sum(t.column == 'done' for t in s.tasks)} done", tone="outline", dot="success")
    yield task_drawer(s)
    yield tour(s)
