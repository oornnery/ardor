"""The Shortcuts page."""

from __future__ import annotations

from ardor import Button, Dialog, Shortcuts

from ...components import demo, page
from ...registry import docs
from .state import ChromeState

SHORTCUTS = {
    "General": [
        ("ctrl+k", "Search pages and actions"),
        ("ctrl+b", "Collapse the sidebar"),
        ("ctrl+d", "Switch the theme"),
    ],
    "Navigation": [("alt+left", "Previous page"), ("alt+right", "Next page")],
    "Editing": [("ctrl+z", "Undo"), ("ctrl+shift+z", "Redo"), ("ctrl+s", "Save")],
}


def shortcuts_inline(s):
    yield Shortcuts(SHORTCUTS)


def shortcuts_dialog(s):
    yield Button("Keyboard shortcuts", icon="keyboard", variant="outline", on_click=ChromeState.open_shortcuts)
    with Dialog(
        open=ChromeState.shortcuts_open, title="Keyboard shortcuts", description="All without leaving the keyboard."
    ):
        yield Shortcuts(SHORTCUTS)


@docs("chrome", "Shortcuts")
def shortcuts(s):
    yield page(
        "Shortcuts",
        "A list of shortcuts in groups, in two columns, with the keys as chips.",
        demo(shortcuts_inline, "Default", "The map goes from group title to `(keys, description)`.", width=44),
        demo(shortcuts_dialog, "Inside a Dialog", "The usual way: a button or `?` opens the list."),
        props={"groups": "Map of group title to list of `(keys, description)`. `ctrl+k` becomes the Ctrl and K chips."},
    )
