"""The Stat page."""

from __future__ import annotations

from ardor import Row, Stat, ToggleGroup

from ...components import demo, page
from ...registry import docs
from .state import ContentState


def stat_basic(s):
    year = s.content.period == "year"
    yield ToggleGroup(ContentState.period, [("month", "Month"), ("year", "Year")], required=True)
    with Row(gap=8, align="start"):
        yield Stat("Revenue", "$561k" if year else "$48.2k", delta="+12%", tone="success")
        yield Stat("Cancellations", "412" if year else "37", delta="+5%", tone="destructive")
        yield Stat("Customers", "1,284")


def stat_small():
    with Row(gap=3):
        yield Stat("Online", "128", size="sm", dot="success")
        yield Stat("On hold", "14", size="sm", dot="warning")
        yield Stat("Offline", "2", size="sm", dot="destructive")


@docs("content", "Stat")
def stat_page(s):
    yield page(
        "Stat",
        "A highlighted number with a label and a change. The piece of any metrics panel.",
        demo(stat_basic, "With a change", "`delta` shows the change and `tone` paints it green or red."),
        demo(stat_small, "Compact", '`size="sm"` becomes the small panel box; `dot` adds a status dot.'),
        props={
            "label": "What the number measures.",
            "value": "The highlighted number.",
            "delta": 'The change (`"+4%"`), below the number.',
            "tone": "The color of the change: `success`, `destructive`...",
            "size": "`default` or `sm` (small box).",
            "dot": "A status dot before the value, with the given tone.",
        },
    )
