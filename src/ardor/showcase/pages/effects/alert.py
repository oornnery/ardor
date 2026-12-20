"""The alert page."""

from __future__ import annotations

from ardor import Button, Text

from ...components import demo, page
from ...registry import docs
from .state import EffectsState


def alert_basic(s):
    yield Button("Show notice", icon="bell", variant="outline", on_click=EffectsState.warn_session)
    yield Text(f"{s.effects.warned} notices opened", muted=True, size="sm")


@docs("effects", "alert")
def alert_page(s):
    yield page(
        "alert",
        "A notice that needs a click to close. For something that can disappear by itself, use `toast`.",
        demo(alert_basic, "Default"),
        props={"message": "The notice text.", "title": "Dialog title.", "ok": "Button text."},
    )
