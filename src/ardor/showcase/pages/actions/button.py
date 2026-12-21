"""The Button page."""

from __future__ import annotations

from ardor import Button, Row, Text

from ...components import demo, page
from ...registry import docs
from .state import ActionsState


def button_basic(s):
    with Row(gap=3):
        yield Button("Count", on_click=ActionsState.click)
        yield Text(f"{s.actions.clicks} clicks", muted=True, size="sm")


def button_variants(s):
    with Row(wrap=True, gap=2, justify="center"):
        yield Button("Default")
        yield Button("Primary", variant="primary")
        yield Button("Secondary", variant="secondary")
        yield Button("Outline", variant="outline")
        yield Button("Ghost", variant="ghost")
        yield Button("Destructive", variant="destructive")
        yield Button("Link", variant="link")


def button_sizes(s):
    with Row(gap=3, align="center"):
        yield Button("Small", size="sm", variant="outline")
        yield Button("Medium", variant="outline")
        yield Button("Large", size="lg", variant="outline")


def button_icons(s):
    with Row(gap=3, align="center", wrap=True, justify="center"):
        yield Button("New", icon="plus")
        yield Button("Next", icon_right="arrow-right", variant="outline")
        yield Button(icon="settings", variant="outline", tooltip="Settings")
        yield Button(icon="trash-2", variant="destructive", size="sm", tooltip="Delete")


def button_tooltip(s):
    yield Button(
        icon="pause" if s.actions.playing else "play",
        variant="outline",
        tooltip="Pause" if s.actions.playing else "Play",
        on_click=ActionsState.toggle_play,
    )


def button_loading(s):
    with Row(gap=3, align="center", wrap=True, justify="center"):
        yield Button("Save", icon="save", loading=s.actions.saving, on_click=ActionsState.save)
        yield Button("Unavailable", variant="secondary", disabled=True)
        yield Button("No permission", variant="outline", icon="lock", disabled=True)


def button_confirm(s):
    if s.actions.project:
        yield Button("Delete project", icon="trash-2", variant="destructive", on_click=ActionsState.ask_delete)
    else:
        with Row(gap=3, align="center"):
            yield Text("Project deleted.", muted=True)
            yield Button("Undo", variant="outline", on_click=ActionsState.restore)


@docs("actions", "Button")
def button(s):
    yield page(
        "Button",
        "Triggers an action. Seven variants, three sizes, icons and a loading state.",
        demo(button_basic, "Default", "`on_click` takes a State method; the handler runs in Python."),
        demo(
            button_variants, "Variants", "`variant` sets the visual weight: one primary per screen, the rest lighter."
        ),
        demo(button_sizes, "Sizes"),
        demo(
            button_icons,
            "With icon",
            "`icon` and `icon_right` take Lucide names; with no text it becomes an icon button.",
        ),
        demo(
            button_tooltip,
            "Icon only",
            "The tooltip is also the accessible name and follows the state (Play, Pause).",
        ),
        demo(button_loading, "Loading and disabled", "An `async` handler writes the state at each `await`."),
        demo(
            button_confirm,
            "Destructive action",
            "`confirm` opens the dialog and only calls the handler if the user accepts.",
        ),
        props={
            "text": "The label. Empty with `icon`, it becomes an icon-only button.",
            "on_click": "Handler called on click. Receives `value` if given.",
            "value": "What the handler receives: per-item actions without a lambda.",
            "variant": "The visual weight of the button.",
            "size": "Height and spacing.",
            "icon": "Lucide icon before the text.",
            "icon_right": "Lucide icon after the text.",
            "tooltip": "Hover hint. On an icon-only button it is also the accessible name, and follows changes.",
            "aria_label": "Accessible name of an icon-only button; wins over `tooltip`.",
            "disabled": "Turns the button off.",
            "loading": "Shows a spinner and ignores clicks.",
            "submit": "Inside a `Form`, submits the form.",
        },
    )
