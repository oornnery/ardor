"""The Sparkline page."""

from __future__ import annotations

from ardor import Column, Row, Sparkline, Text, ToggleGroup

from ...components import demo, page
from ...registry import docs
from .state import ChartsState

METRICS = {"orders": [4, 7, 5, 9, 8, 12, 11, 15], "visits": [30, 26, 31, 24, 22, 20, 18, 17]}


def spark_basic(s):
    values = METRICS[s.charts.metric or "orders"]
    yield ToggleGroup(ChartsState.metric, [("orders", "Orders"), ("visits", "Visits")], required=True)
    yield Column(Sparkline(values, label="Last 8 days"), width=32)
    yield Text(f"Last value: {values[-1]}", muted=True, size="sm")


def spark_rows(s):
    rows = (
        ("Orders", [4, 7, 5, 9, 8, 12, 11, 15], "152"),
        ("Visits", [30, 26, 31, 24, 22, 20, 18, 17], "1,204"),
        ("Conversion", [3, 3, 4, 4, 3, 5, 5, 6], "3.8%"),
    )
    for name, values, total in rows:
        with Row(gap=4, align="center", key=name):
            yield Column(Text(name, muted=True, size="sm"), width=24)
            yield Column(Sparkline(values, label=name), width=32)
            yield Text(total, weight="medium", size="sm")


@docs("charts", "Sparkline")
def sparkline(s):
    yield page(
        "Sparkline",
        "A compact line with no axes or legend: fits in a table cell or beside a number.",
        demo(spark_basic, "Default", "Fills the container width; `Column(width=...)` limits it."),
        demo(spark_rows, "In summary rows", "Each row has its own scale.", width=24),
        props={
            "values": "The list of numbers, in time order.",
            "label": "Description for screen readers.",
        },
    )
