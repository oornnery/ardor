"""The menubar at the top of the window: the commands of the app, by subject."""

from __future__ import annotations

from ardor import Menubar, MenubarMenu, MenuCheck, MenuRadio, MenuSeparator

from ..commands import item
from ..components import set_app_mode
from ..state import Showcase

MODES = [("light", "Light"), ("dark", "Dark"), ("system", "System")]


def menubar(s: Showcase) -> Menubar:
    return Menubar(
        MenubarMenu("File", [item("settings"), MenuSeparator(), item("quit")]),
        MenubarMenu(
            "View",
            [
                MenuRadio(s.look.mode, MODES, on_change=set_app_mode),
                MenuSeparator(),
                MenuCheck("Compact", s.look.scale < 100, on_change=Showcase.set_compact, icon="minimize-2"),
                item("sidebar"),
                item("themes"),
            ],
        ),
        MenubarMenu(
            "Go",
            [
                item("palette"),
                item("home"),
                MenuSeparator(),
                item("back"),
                item("forward"),
                MenuSeparator(),
                item("previous"),
                item("next"),
            ],
        ),
        MenubarMenu("Help", [item("shortcuts"), item("github"), MenuSeparator(), item("about")]),
        key="menubar",
    )
