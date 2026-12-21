"""The every page."""

from __future__ import annotations

from ardor import Button, Row, Text

from ...components import demo, page
from ...registry import docs
from .state import EffectsState


def every_clock(s):
    e = s.effects
    with Row(gap=3, align="center"):
        yield Button("Stop clock" if e.ticking else "Start clock", icon="clock", on_click=EffectsState.toggle_clock)
        yield Text(e.clock, mono=True, weight="medium")
    yield Text(f"{e.seconds} ticks", muted=True, size="sm")


@docs("effects", "every")
def every_page(s):
    yield page(
        "every",
        "Calls a handler every so many seconds, until you stop it with `stop_every`.",
        demo(every_clock, "Clock", "Calling `every` again with the same handler changes the interval."),
        props={"seconds": "The interval, in seconds.", "handler": "The handler called on each tick."},
    )
