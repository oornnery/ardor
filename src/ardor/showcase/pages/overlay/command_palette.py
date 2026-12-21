"""The CommandPalette page."""

from __future__ import annotations

from ardor import Button, CommandPalette, MenuItem, MenuLabel, Row, Text

from ...components import demo, page
from ...registry import docs
from .state import OverlayState


def palette_basic(s):
    with Row(gap=3, align="center"):
        yield Button("Open commands", icon="command", variant="outline", on_click=OverlayState.open_palette)
        yield Text(f"Last: {s.overlay.picked or 'none'}", muted=True, size="sm")
    yield CommandPalette(
        open=OverlayState.palette,
        placeholder="Type a command...",
        items=[
            MenuLabel("Project"),
            MenuItem("New file", OverlayState.pick, "New file", icon="file-plus"),
            MenuItem("Open folder", OverlayState.pick, "Open folder", icon="folder-open"),
            MenuLabel("Appearance"),
            MenuItem("Dark theme", OverlayState.pick, "Dark theme", icon="moon"),
            MenuItem("Light theme", OverlayState.pick, "Light theme", icon="sun"),
        ],
    )


def palette_query(s):
    with Row(gap=3, align="center"):
        yield Button("Find contact", icon="phone", variant="outline", on_click=OverlayState.open_palette_calls)
        yield Text(f"Typed: {s.overlay.typed or '-'} | Last: {s.overlay.picked or 'none'}", muted=True, size="sm")
    yield CommandPalette(
        open=OverlayState.palette_calls,
        placeholder="Name or number...",
        items=[MenuItem("Ann Smith", OverlayState.call, "Ann Smith", icon="user")],
        on_query=OverlayState.set_typed,
        on_submit=OverlayState.call,
        submit_label="Call {query}",
    )


@docs("overlay", "CommandPalette")
def command_palette(s):
    yield page(
        "CommandPalette",
        "A global command search: type to filter, arrows pick, Enter fires, Esc closes.",
        demo(
            palette_basic,
            "Default",
            "Also opens with `Ctrl+K`. Here, the shortcut opens the search of the showcase itself, "
            "which is a `CommandPalette`.",
        ),
        demo(
            palette_query,
            "Typed text",
            "`on_query` receives the text while typing; when no item matches, Enter calls `on_submit` with it.",
        ),
        props={
            "open": "A boolean state field: turns the search on and off.",
            "items": "List of `MenuItem`, `MenuLabel` and `MenuSeparator`.",
            "placeholder": "Text of the search field.",
            "on_change": "Handler called on open or close.",
            "on_query": "`on_query(state, text)`: what was typed, after a pause (empty on close). "
            "Up to 200 characters.",
            "on_submit": "`on_submit(state, text)`: Enter when no item matches; a row that uses the text appears.",
            "submit_label": 'Label of that row, with `{query}` in place of the text (default `Use "{query}"`).',
        },
    )
