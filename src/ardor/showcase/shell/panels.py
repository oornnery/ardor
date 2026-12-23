"""The floating panels: the shortcuts dialog and the command palette (Ctrl+K)."""

from __future__ import annotations

from functools import cache

from ardor import CommandPalette, Dialog, Link, MenuItem, MenuLabel, Shortcuts
from ardor.components.overlay import MenuEntry

from ..commands import COMMANDS, item, shortcut_groups
from ..components import prose
from ..registry import GROUPS, ordered
from ..state import Showcase


def shortcuts_dialog(s: Showcase):
    with Dialog(
        open=Showcase.shortcuts_open,
        title="Keyboard shortcuts",
        description="The Ctrl and Alt ones work even with a field focused.",
        width="44rem",
        key="shortcuts-dialog",
    ):
        yield Shortcuts(shortcut_groups())
        yield prose('In your app: `App(keys={"ctrl+b": State.method})`.')


def about_dialog(s: Showcase):
    with Dialog(
        open=Showcase.about_open,
        title="About ardor",
        description="Desktop UI in Python with the shadcn/ui look.",
        key="about-dialog",
    ):
        yield Link("github.com/oornnery/ardor", href="https://github.com/oornnery/ardor")


@cache
def palette_items() -> tuple[MenuEntry, ...]:
    """Every command and every page. The list is the same on every render, and it has some two hundred items."""
    items: list[MenuEntry] = [MenuLabel("Commands"), *(item(name) for name in COMMANDS if name != "palette")]
    for group in GROUPS.values():
        if docs := ordered(group.key):
            items.append(MenuLabel(group.title))
            items += [MenuItem(d.name, to=d.slug, icon=group.icon) for d in docs]
    return tuple(items)


def palette(s: Showcase):
    yield CommandPalette(
        open=Showcase.palette, placeholder="Search components and actions...", items=palette_items(), key="palette"
    )
