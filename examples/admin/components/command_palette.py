"""The Ctrl+K palette: go to a page or run an action."""

from __future__ import annotations

from ardor import CommandPalette, MenuItem, MenuLabel

from ..screens import SCREENS
from ..state import Admin


def command_palette(s: Admin):
    yield CommandPalette(
        open=Admin.palette,
        placeholder="Search pages and actions...",
        items=[
            MenuLabel("Go to"),
            *(MenuItem(v.title, to=k, icon=v.icon) for k, v in SCREENS.items()),
            MenuLabel("Actions"),
            MenuItem("New customer", Admin.open_new, icon="user-plus", shortcut="Ctrl+N"),
            MenuItem("Light theme" if s.dark else "Dark theme", Admin.toggle_dark, icon="sun-moon", shortcut="Ctrl+D"),
            MenuItem("Collapse the sidebar", Admin.toggle_sidebar, icon="panel-left", shortcut="Ctrl+B"),
            MenuItem("Quit", Admin.ask_quit, icon="log-out", destructive=True),
        ],
    )
