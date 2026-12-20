"""The stop_every page."""

from __future__ import annotations

from ardor import Button, Card, Row, Text

from ...components import demo, page
from ...registry import docs
from .state import EffectsState


def stop_countdown(s):
    e = s.effects
    with Row(gap=3, align="center"):
        yield Button("Start", icon="timer", loading=e.counting, on_click=EffectsState.start_countdown)
        yield Button("Stop", variant="outline", disabled=not e.counting, on_click=EffectsState.stop_countdown)
    yield Card(Text(f"{e.left} s", mono=True, size="lg", weight="semibold"), title="Countdown")


@docs("effects", "stop_every")
def stop_every_page(s):
    yield page(
        "stop_every",
        "Stops the timer of a handler. The handler can turn itself off when the count ends.",
        demo(stop_countdown, "Countdown", "At zero, `count_down` calls `stop_every` on itself.", width=20),
        props={"handler": "The handler that was passed to `every`."},
    )
