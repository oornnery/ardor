"""The toast page."""

from __future__ import annotations

from ardor import Button, Row, Text
from ardor.effects.effects import Tone

from ...components import demo, page
from ...registry import docs
from .state import EffectsState

TONES: tuple[tuple[Tone, str], ...] = (
    ("default", "Default"),
    ("success", "Success"),
    ("info", "Info"),
    ("warning", "Warning"),
    ("destructive", "Error"),
)


def toast_tones(s):
    with Row(gap=2, wrap=True, justify="center"):
        for tone, label in TONES:
            yield Button(label, variant="outline", on_click=EffectsState.show_toast, value=tone, key=tone)
    yield Text(f"{s.effects.toasts} notices shown", muted=True, size="sm")


def toast_long(s):
    yield Button("Backup", icon="database-backup", variant="outline", on_click=EffectsState.show_long_toast)


def toast_action(s):
    yield Text(", ".join(s.effects.notes) or "No notes", key="notes")
    yield Button(
        "Delete last",
        icon="trash-2",
        variant="outline",
        disabled=not s.effects.notes,
        on_click=EffectsState.delete_note,
    )


@docs("effects", "toast")
def toast_page(s):
    yield page(
        "toast",
        "A temporary notice in the corner of the window, blocking nothing. Call it from any handler.",
        demo(toast_tones, "Tones", "`tone` picks the color and the icon; `description` adds a supporting line."),
        demo(toast_long, "Longer on screen", "`duration` is in seconds (the default is 4)."),
        demo(
            toast_action,
            "With an action",
            '`action=("Undo", handler)` adds a button: it runs the handler and closes the notice.',
            width=22,
        ),
        props={
            "text": "The main text.",
            "tone": "`default`, `success`, `warning`, `destructive` or `info`.",
            "description": "Supporting line below the text.",
            "duration": "Seconds until it disappears.",
            "action": "A `(label, handler)` pair: the button runs `handler` like any handler and closes the notice.",
            "App(toast_position=)": "The corner for notices, on `App`: `bottom-right` (default), `bottom-center`, "
            "`bottom-left`, `top-right`, `top-center` or `top-left`.",
        },
    )
