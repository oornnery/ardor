"""The choose page."""

from __future__ import annotations

from ardor import Button, Text

from ...components import demo, page
from ...registry import docs
from .state import EffectsState


def choose_basic(s):
    yield Button("Export", icon="download", variant="outline", on_click=EffectsState.ask_format)
    yield Text(f"Format: {s.effects.export_format or 'none'}", muted=True, size="sm")


@docs("effects", "choose")
def choose_page(s):
    yield page(
        "choose",
        "Asks for one option from a list. The handler receives the option text; Esc cancels.",
        demo(choose_basic, "Default", "Each option is a text; the handler receives the chosen one."),
        props={
            "message": "The prompt text.",
            "options": "List of texts.",
            "on_pick": "Handler that receives the chosen option.",
            "value": "If given, the handler receives `(value, option)`.",
            "title": "Dialog title.",
            "cancel": "Cancel button text.",
        },
    )
