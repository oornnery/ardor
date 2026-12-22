"""The menubar of the header: the app actions that are also in the palette and the shortcuts."""

from __future__ import annotations

from ardor import Menubar, MenubarMenu, MenuCheck, MenuItem, MenuRadio, MenuSeparator

from ..components import set_app_mode
from ..state import Showcase


def menubar(s: Showcase):
    modes = [("light", "Light"), ("dark", "Dark"), ("system", "System")]
    yield Menubar(
        MenubarMenu(
            "File",
            [
                MenuItem("Open settings...", to="settings", icon="settings"),
                MenuSeparator(),
                MenuItem("Quit", Showcase.quit, icon="log-out", shortcut="Ctrl+Q"),
            ],
        ),
        MenubarMenu(
            "View",
            [
                MenuRadio(s.look.mode, modes, on_change=set_app_mode),
                MenuSeparator(),
                MenuCheck("Compact", s.look.scale < 100, on_change=Showcase.set_compact, icon="minimize-2"),
                MenuItem("Toggle the sidebar", Showcase.toggle_sidebar, icon="panel-left", shortcut="Ctrl+B"),
                MenuItem("Themes...", Showcase.open_themes, icon="palette", shortcut="Ctrl+,"),
                MenuItem("Shortcuts...", Showcase.open_shortcuts, icon="keyboard", shortcut="Ctrl+/"),
            ],
        ),
        MenubarMenu(
            "Go",
            [
                MenuItem("Search pages...", Showcase.open_palette, icon="search", shortcut="Ctrl+K"),
                MenuItem("Home", to="home", icon="house"),
            ],
        ),
        MenubarMenu(
            "Help",
            [
                MenuItem("About ardor...", Showcase.open_about, icon="info"),
                MenuItem("GitHub", href="https://github.com/oornnery/ardor", icon="github"),
            ],
        ),
        key="menubar",
    )
