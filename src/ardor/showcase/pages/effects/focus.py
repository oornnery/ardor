"""The focus page."""

from __future__ import annotations

from ardor import Button, Input, Text

from ...components import demo, page
from ...registry import docs
from .state import SysState


def focus_basic(s):
    yield Input(s.effects.sys.name, label="Name", key="fx-name", placeholder="Mary")
    yield Button("Focus the field", icon="text-cursor", variant="outline", on_click=SysState.focus_name)
    yield Text(
        s.effects.sys.focus_hint or "Click the button and type without touching the field.", muted=True, size="sm"
    )


@docs("effects", "focus")
def focus_page(s):
    yield page(
        "focus",
        "Puts the focus on the component with that `key=`. Useful after a form error.",
        demo(focus_basic, "Default", 'The field has `key="fx-name"`; the handler calls `focus("fx-name")`.', width=22),
        props={"key": "The component `key=`."},
    )
