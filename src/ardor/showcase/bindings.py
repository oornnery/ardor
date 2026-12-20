"""The app shortcuts: one table that feeds `App(keys=...)` and the shortcuts dialog."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .components import DemoUi
from .state import Showcase

type Handler = Callable[..., Any]


@dataclass(frozen=True, slots=True)
class Binding:
    """An app shortcut: the key, what it does and (if the app handles it) the handler."""

    keys: str
    label: str
    group: str
    handler: Handler | None = None


BINDINGS = (
    Binding("Ctrl+K", "Search pages and actions", "General"),  # the CommandPalette opens by itself
    Binding("Ctrl+B", "Collapse or open the sidebar", "General", Showcase.toggle_sidebar),
    Binding("Ctrl+D", "Switch between light and dark theme", "General", Showcase.toggle_theme),
    Binding("Ctrl+,", "Open the themes", "General", Showcase.open_themes),
    Binding("Ctrl+/", "See the shortcuts", "General", Showcase.open_shortcuts),
    Binding("Alt+←", "Previous page", "Navigation", DemoUi.previous_page),
    Binding("Alt+→", "Next page", "Navigation", DemoUi.next_page),
    Binding("↑ ↓", "Move in the list", "Command palette"),
    Binding("Enter", "Open the chosen item", "Command palette"),
    Binding("Esc", "Close the palette, the panel or the dialog", "Command palette"),
    Binding("Tab", "Go to the next control", "Demos"),
    Binding("← →", "Switch tab (Preview and Code)", "Demos"),
)


def app_keys() -> dict[str, Handler]:
    names = {"←": "arrowleft", "→": "arrowright"}
    return {"+".join(names.get(part, part) for part in b.keys.split("+")): b.handler for b in BINDINGS if b.handler}
