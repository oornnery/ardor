"""The RelativeTime page."""

from __future__ import annotations

from datetime import datetime, timedelta

from ardor import Button, Column, RelativeTime, Row, Text

from ...components import demo, page
from ...registry import docs
from .state import ContentState

NOW = datetime(2026, 12, 19, 14, 30)


def relative_past():
    ago = {"just now": timedelta(seconds=20), "minutes": timedelta(minutes=3), "hours": timedelta(hours=5)}
    ago |= {"days": timedelta(days=9), "months": timedelta(days=75)}
    with Column(gap=2):
        for label, delta in ago.items():
            with Row(gap=3):
                yield Text(label, muted=True, size="sm", width=24)
                yield RelativeTime(NOW - delta, now=NOW)


def relative_future():
    with Row(gap=3):
        yield Text("Meeting", weight="medium")
        yield RelativeTime(NOW + timedelta(hours=2), now=NOW)
        yield Text("·", muted=True)
        yield Text("Invoice", weight="medium")
        yield RelativeTime(NOW + timedelta(days=4), now=NOW)


def relative_live(s):
    with Row(gap=3):
        yield Text("Saved")
        yield RelativeTime(s.content.saved_at)
        yield Button("Save now", size="sm", variant="outline", on_click=ContentState.save)


@docs("content", "RelativeTime")
def relative_time_page(s):
    yield page(
        "RelativeTime",
        "A date like “3 min ago”. The full date shows on hover.",
        demo(relative_past, "In the past", "`now=` fixes the “now”, which helps in tests.", width=24),
        demo(relative_future, "In the future", "Dates ahead become “in 2 h”.", width=30),
        demo(relative_live, "With state", "The text is computed when it is built; save again and see “just now”."),
        props={
            "when": "The date (`datetime`).",
            "now": "The reference “now”; without it, the clock is used.",
        },
    )
