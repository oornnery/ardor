"""The prompt page."""

from __future__ import annotations

from ardor import Badge, Button, Row, Text

from ...components import demo, page
from ...registry import docs
from .state import EffectsState


def prompt_basic(s):
    with Row(gap=3, align="center"):
        yield Badge(s.effects.project, tone="outline")
        yield Button("Rename", icon="pencil", variant="outline", on_click=EffectsState.ask_rename)


def prompt_value(s):
    for name in s.effects.files:
        with Row(gap=3, align="center", justify="between", key=name):
            yield Text(name, mono=True, size="sm")
            yield Button(
                icon="pencil",
                size="sm",
                variant="ghost",
                on_click=EffectsState.ask_rename_file,
                value=name,
                tooltip="Rename",
            )


@docs("effects", "prompt")
def prompt_page(s):
    yield page(
        "prompt",
        "Asks for text in a dialog. `Cancel` or Esc do not call the handler.",
        demo(prompt_basic, "Default", "`initial` comes prefilled; the handler receives the text."),
        demo(prompt_value, "With value", "The handler receives `(value, text)`.", width=18),
        props={
            "message": "The prompt text.",
            "on_submit": "Handler that receives the typed text.",
            "value": "If given, the handler receives `(value, text)`.",
            "title": "Dialog title.",
            "initial": "Initial text of the field.",
            "placeholder": "Placeholder of the empty field.",
            "ok": "Confirm button text.",
            "cancel": "Cancel button text.",
        },
    )
