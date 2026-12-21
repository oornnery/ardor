"""The floating panels: the shortcuts dialog and the command palette (Ctrl+K)."""

from __future__ import annotations

from ardor import CommandPalette, Dialog, Link, MenuItem, MenuLabel, Shortcuts
from ardor.components.overlay import MenuEntry

from ..bindings import BINDINGS
from ..components import prose
from ..registry import FIXED, GROUPS, ordered
from ..state import Showcase


def shortcuts_dialog(s: Showcase):
    groups: dict[str, list[tuple[str, str]]] = {}
    for b in BINDINGS:
        groups.setdefault(b.group, []).append((b.keys, b.label))
    with Dialog(
        open=Showcase.shortcuts_open,
        title="Keyboard shortcuts",
        description="The Ctrl and Alt ones work even with a field focused.",
        width="44rem",
        key="shortcuts-dialog",
    ):
        yield Shortcuts(groups)
        yield prose('In your app: `App(keys={"ctrl+b": State.method})`.')


def about_dialog(s: Showcase):
    with Dialog(
        open=Showcase.about_open,
        title="About ardor",
        description="Desktop UI in Python with the shadcn/ui look.",
        key="about-dialog",
    ):
        yield Link("github.com/oornnery/ardor", href="https://github.com/oornnery/ardor")


def commands() -> list[MenuEntry]:
    return [
        MenuItem("Toggle light and dark theme", Showcase.toggle_theme, icon="sun-moon", shortcut="Ctrl+D"),
        MenuItem("Open the themes", Showcase.open_themes, icon="palette", shortcut="Ctrl+,"),
        MenuItem("See the shortcuts", Showcase.open_shortcuts, icon="keyboard", shortcut="Ctrl+/"),
        MenuItem("Go to settings", to="settings", icon="settings"),
        MenuItem("Collapse the sidebar", Showcase.toggle_sidebar, icon="panel-left", shortcut="Ctrl+B"),
    ]


def palette(s: Showcase):
    items: list[MenuEntry] = [MenuLabel("Commands"), *commands()]
    items.append(MenuLabel("Pages"))
    items += [MenuItem(title, to=slug, icon=icon) for slug, (title, icon) in FIXED.items()]
    for group in GROUPS.values():
        if docs := ordered(group.key):
            items.append(MenuLabel(group.title))
            items += [MenuItem(d.name, to=d.slug, icon=group.icon) for d in docs]
    yield CommandPalette(open=Showcase.palette, placeholder="Search components and actions...", items=items)
