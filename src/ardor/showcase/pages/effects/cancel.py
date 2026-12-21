"""The cancel page."""

from __future__ import annotations

from ardor import Button, Row, Text

from ...components import demo, page
from ...registry import docs
from .state import EffectsState


def cancel_report(s):
    e = s.effects
    with Row(gap=2):
        yield Button("Build report", icon="file-text", loading=e.reporting, on_click=EffectsState.ask_report)
        yield Button("Cancel", variant="outline", disabled=not e.reporting, on_click=EffectsState.cancel_report)
    yield Text(e.report_status, muted=True, size="sm")


@docs("effects", "cancel")
def cancel_page(s):
    yield page(
        "cancel",
        "Cancels a `background` task. If queued, it never starts; if running, the result is discarded.",
        demo(cancel_report, "Default", "A thread does not die midway, but `on_done` no longer runs.", width=22),
        props={"key": "The key given to `background(..., key=...)`."},
    )
