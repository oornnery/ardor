"""The set_keys page."""

from __future__ import annotations

from ardor import Button, Row, Text

from ...components import demo, page
from ...registry import docs
from .state import EffectsState


def keys_rebind(s):
    e = s.effects
    with Row(gap=2):
        yield Button("Bind Alt+J", variant="outline", disabled=e.bound, on_click=EffectsState.bind_key)
        yield Button("Unbind", variant="outline", disabled=not e.bound, on_click=EffectsState.unbind_key)
    yield Text(f"Alt+J pressed {e.pings} times" if e.bound else "Alt+J is not bound", muted=True, size="sm")


@docs("effects", "set_keys")
def set_keys_page(s):
    yield page(
        "set_keys",
        "Replaces the `App(keys=)` shortcuts for the session, for a user who rebinds them. The menu's shortcuts stay.",
        demo(keys_rebind, "Default", "Bind, then press Alt+J anywhere in the window.", width=22),
        props={"keys": '`{"Ctrl+K": handler}`, like `App(keys=)`. An empty mapping clears them.'},
    )
