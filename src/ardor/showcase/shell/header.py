"""The header: sidebar trigger, breadcrumb, search, theme toggle and the themes panel."""

from __future__ import annotations

from ardor import Breadcrumb, Button, Header, SearchButton, Separator, SidebarTrigger, Spacer, current_page

from ..registry import DOCS, FIXED, GROUPS, ordered
from ..state import Showcase
from .menubar import menubar
from .themes import themes_popover


def breadcrumb(here: str):
    if here in FIXED:
        return [("ardor", "home"), (FIXED[here][0], here)]
    doc = DOCS[here]
    group = GROUPS[doc.group]
    return [("ardor", "home"), (group.title, ordered(doc.group)[0].slug), (doc.name, here)]


def header(s: Showcase):
    with Header():
        yield SidebarTrigger(Showcase.collapsed)
        yield Separator(orientation="vertical", height=4)
        yield from menubar(s)
        yield Separator(orientation="vertical", height=4)
        yield Breadcrumb(breadcrumb(current_page()), to=True)
        yield Spacer()
        yield SearchButton("Search components...")
        yield Button(
            icon="sun-moon",
            variant="ghost",
            size="sm",
            tooltip="Light/dark theme (Ctrl+D)",
            on_click=Showcase.toggle_theme,
            key="theme",
        )
        yield themes_popover(s)
