"""The header: sidebar trigger, history, breadcrumb, search, theme toggle and the themes panel."""

from __future__ import annotations

from ardor import Breadcrumb, Button, Header, SearchButton, Separator, SidebarTrigger, Spacer, current_page

from ..commands import COMMANDS
from ..registry import DOCS, FIXED, GROUPS, ordered
from ..state import Showcase
from .themes import themes_popover


def breadcrumb(here: str):
    if here in FIXED:
        return [("ardor", "home"), (FIXED[here][0], here)]
    doc = DOCS[here]
    group = GROUPS[doc.group]
    return [("ardor", "home"), (group.title, ordered(doc.group)[0].slug), (doc.name, here)]


def icon_button(name: str, tooltip: str) -> Button:
    c = COMMANDS[name]
    return Button(icon=c.icon, variant="ghost", size="sm", tooltip=tooltip, on_click=c.handler, key=name)


def header(s: Showcase):
    with Header():
        yield SidebarTrigger(Showcase.collapsed)
        yield Separator(orientation="vertical", height=4)
        yield icon_button("back", "Back")
        yield icon_button("forward", "Forward")
        yield Breadcrumb(breadcrumb(current_page()), to=True)
        yield Spacer()
        yield SearchButton("Search components...")
        yield Spacer()
        yield icon_button("theme", "Light/dark theme (Ctrl+D)")
        yield themes_popover(s)
