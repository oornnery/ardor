"""What the app can do, in one table: the menubar, the sidebar menu, the palette, the shortcuts dialog and
`App(keys=...)` all read it, so a command has the same name, icon and key everywhere."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ardor import MenuItem

from .components import DemoUi
from .state import Showcase

type Handler = Callable[..., Any]


@dataclass(frozen=True, slots=True)
class Command:
    title: str
    icon: str
    handler: Handler | None = None
    keys: str | None = None
    to: str | None = None
    href: str | None = None


COMMANDS = {
    "palette": Command("Search pages and actions", "search", Showcase.open_palette, "Ctrl+K"),
    "sidebar": Command("Toggle the sidebar", "panel-left", Showcase.toggle_sidebar, "Ctrl+B"),
    "theme": Command("Switch between light and dark theme", "sun-moon", Showcase.toggle_theme, "Ctrl+D"),
    "themes": Command("Open the themes", "palette", Showcase.open_themes, "Ctrl+,"),
    "shortcuts": Command("See the shortcuts", "keyboard", Showcase.open_shortcuts, "Ctrl+/"),
    "back": Command("Back", "arrow-left", Showcase.go_back),
    "forward": Command("Forward", "arrow-right", Showcase.go_forward),
    "previous": Command("Previous page", "chevron-left", DemoUi.previous_page, "Alt+←"),
    "next": Command("Next page", "chevron-right", DemoUi.next_page, "Alt+→"),
    "home": Command("Home", "house", to="home"),
    "settings": Command("Settings", "settings", to="settings"),
    "about": Command("About ardor", "info", Showcase.open_about),
    "github": Command("GitHub", "github", href="https://github.com/oornnery/ardor"),
    "quit": Command("Quit", "log-out", Showcase.quit, "Ctrl+Q"),
}
PALETTE_KEY = "Ctrl+K"  # the CommandPalette opens by itself

# keys the components handle on their own: only for the dialog
FIXED_KEYS = {
    "Command palette": [
        ("↑ ↓", "Move in the list"),
        ("Enter", "Open the chosen item"),
        ("Esc", "Close the palette, the panel or the dialog"),
    ],
    "Demos": [("Tab", "Go to the next control"), ("← →", "Switch tab (Preview and Code)")],
}


def item(name: str) -> MenuItem:
    """The command as an item of any menu."""
    c = COMMANDS[name]
    return MenuItem(c.title, c.handler, icon=c.icon, shortcut=c.keys, to=c.to, href=c.href, key=name)


def shortcut_groups() -> dict[str, list[tuple[str, str]]]:
    return {"General": [(c.keys, c.title) for c in COMMANDS.values() if c.keys], **FIXED_KEYS}


def app_keys() -> dict[str, Handler]:
    names = {"←": "arrowleft", "→": "arrowright"}
    return {
        "+".join(names.get(part, part) for part in c.keys.split("+")): c.handler
        for c in COMMANDS.values()
        if c.keys and c.handler and c.keys != PALETTE_KEY
    }
