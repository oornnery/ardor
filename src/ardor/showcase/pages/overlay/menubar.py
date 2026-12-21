"""The Menubar page."""

from __future__ import annotations

from ardor import Menubar, MenubarMenu, MenuCheck, MenuItem, MenuSeparator, MenuSub, Text

from ...components import demo, page
from ...registry import docs
from .state import OverlayState


def menubar_basic(s):
    yield Menubar(
        MenubarMenu(
            "File",
            [
                MenuItem("New", OverlayState.pick, "New file", icon="file-plus", shortcut="Ctrl+N"),
                MenuItem("Open...", OverlayState.pick, "Open file", icon="folder-open", shortcut="Ctrl+O"),
                MenuSeparator(),
                MenuItem("Quit", OverlayState.pick, "Quit", icon="log-out"),
            ],
        ),
        MenubarMenu(
            "Edit",
            [
                MenuItem("Undo", OverlayState.pick, "Undo", shortcut="Ctrl+Z"),
                MenuItem("Redo", OverlayState.pick, "Redo", shortcut="Ctrl+Shift+Z"),
            ],
        ),
        MenubarMenu(
            "View",
            [
                MenuCheck("Show grid", OverlayState.grid),
                MenuSub(
                    "Zoom",
                    [
                        MenuItem("Zoom in", OverlayState.pick, "Zoom in"),
                        MenuItem("Zoom out", OverlayState.pick, "Zoom out"),
                    ],
                ),
            ],
        ),
        MenubarMenu("Help", [MenuItem("Documentation", OverlayState.pick, "Documentation", icon="book-open")]),
    )
    yield Text(f"Last command: {s.overlay.picked or 'none'}", muted=True, size="sm")


@docs("overlay", "Menubar")
def menubar(s):
    yield page(
        "Menubar",
        "A menu bar in the window: a click opens, hovering switches menu and the arrows move between them.",
        demo(
            menubar_basic, "Default", "Each `MenubarMenu` has a label and the same items as `DropdownMenu`.", width=28
        ),
        also=("MenubarMenu",),
        props={
            "menus": "One or more `MenubarMenu`, as arguments.",
            "label": "Name of the bar for screen readers.",
        },
    )
