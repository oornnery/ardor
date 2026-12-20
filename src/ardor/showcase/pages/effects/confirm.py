"""The confirm page."""

from __future__ import annotations

from ardor import Button, Row, Text

from ...components import demo, page
from ...registry import docs
from .state import FILES, EffectsState


def confirm_basic(s):
    yield Button("Discard changes", variant="outline", icon="trash-2", on_click=EffectsState.ask_discard)
    yield Text(s.effects.answer, muted=True, size="sm")


def confirm_value(s):
    for name in s.effects.files:
        with Row(gap=3, align="center", justify="between", key=name):
            yield Text(name, mono=True, size="sm")
            yield Button(
                icon="trash-2",
                size="sm",
                variant="ghost",
                on_click=EffectsState.ask_remove,
                value=name,
                tooltip="Remove",
            )
    if len(s.effects.files) < len(FILES):
        yield Button("Restore list", variant="outline", size="sm", on_click=EffectsState.restore_files)


@docs("effects", "confirm")
def confirm_page(s):
    yield page(
        "confirm",
        "A yes or no question. The answer calls `on_yes` (or `on_no`) like an ordinary handler.",
        demo(confirm_basic, "Default", "`on_no` is optional; `destructive` paints the button red."),
        demo(confirm_value, "One question per item", "`value=` carries the item to the handler, no lambda.", width=18),
        props={
            "message": "The question text.",
            "on_yes": "Handler called if the user accepts.",
            "value": "What the handlers receive.",
            "on_no": "Handler called if the user declines or closes.",
            "title": "Dialog title.",
            "yes": "Accept button text.",
            "no": "Decline button text.",
            "destructive": "Paints the accept button red.",
        },
    )
