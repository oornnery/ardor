"""The Toggle page."""

from __future__ import annotations

from ardor import Row, Text, Toggle

from ...components import demo, page
from ...registry import docs
from .state import ActionsState


def toggle_icons(s):
    with Row(gap=2):
        yield Toggle(ActionsState.bold, icon="bold", tooltip="Bold")
        yield Toggle(ActionsState.italic, icon="italic", tooltip="Italic")
    yield Text(f"Bold: {'yes' if s.actions.bold else 'no'}. Italic: {'yes' if s.actions.italic else 'no'}.",
               muted=True, size="sm")  # fmt: skip


def toggle_label(s):
    yield Toggle(ActionsState.pinned, "Pin to top", icon="pin")


def toggle_disabled(s):
    with Row(gap=2):
        yield Toggle(False, icon="underline", disabled=True, tooltip="Unavailable")
        yield Toggle(True, "On", disabled=True)


@docs("actions", "Toggle")
def toggle(s):
    yield page(
        "Toggle",
        "A button that stays pressed. Binds to a boolean state field.",
        demo(toggle_icons, "Icon only", "`Toggle(State.field)` reads and writes by itself, no handler."),
        demo(toggle_label, "With text"),
        demo(toggle_disabled, "Disabled"),
        props={
            "target": "A boolean field (`State.field`) or a plain value with `on_change`.",
            "label": "The button text.",
            "icon": "Lucide icon.",
            "on_change": "Handler that receives the new value; replaces the automatic write.",
            "disabled": "Turns the toggle off.",
        },
    )
