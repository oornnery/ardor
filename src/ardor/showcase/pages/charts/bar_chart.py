"""The BarChart page."""

from __future__ import annotations

from ardor import BarChart, Row, Switch, ToggleGroup

from ...components import demo, page
from ...registry import docs
from .samples import WIDE
from .state import ChartsState

SEATS = (
    ("North", 420),
    ("South", 380),
    ("East", 295),
    ("West", 240),
    ("Center", 180),
)


REGIONS = {"Planned": (400, 350, 300, 250), "Actual": (420, 380, 295, 240)}
QUARTERS = ("North", "South", "East", "West")


def bar_basic(s):
    seats = SEATS[:3] if s.charts.ranking == "top" else SEATS
    yield ToggleGroup(ChartsState.ranking, [("all", "All"), ("top", "Top three")], required=True)
    yield BarChart(seats, aspect=2.5, label="Sales by region")


def bar_groups(s):
    yield BarChart(
        REGIONS,
        QUARTERS,
        stacked=s.charts.stacked,
        horizontal=s.charts.horizontal,
        legend=True,
        label="Target and result by region",
    )
    with Row(gap=5):
        yield Switch(ChartsState.stacked, "Stack")
        yield Switch(ChartsState.horizontal, "Lay flat")


def bar_horizontal(s):
    yield BarChart(SEATS, horizontal=True, label="Sales by region, in horizontal bars")


@docs("charts", "BarChart")
def bar_chart(s):
    yield page(
        "BarChart",
        "Vertical or horizontal bars, of one series (list of pairs) or several (side by side or stacked).",
        demo(bar_basic, "One series", "A list of `(label, value)` is enough.", width=WIDE),
        demo(bar_groups, "Several series", "`stacked` and `horizontal` combine.", width=WIDE),
        demo(bar_horizontal, "Horizontal", "Good for long labels and rankings.", width=WIDE),
        props={
            "data": "List of `(label, value)` or map of series to values.",
            "labels": "The category labels (with several series).",
            "horizontal": "Lays the bars flat.",
            "stacked": "Stacks the series.",
            "legend": "Shows the legend.",
            "aspect": "Width:height ratio (vertical bars).",
            "label": "Description for screen readers.",
        },
    )
