"""The PieChart page."""

from __future__ import annotations

from ardor import PieChart, Switch, ToggleGroup

from ...components import demo, page
from ...registry import docs
from .state import ChartsState

BROWSERS = {"Chrome": 275, "Safari": 200, "Firefox": 187, "Edge": 173, "Other": 90}
PAYMENTS = {"Card": 540, "Transfer": 320, "Cash": 140}
TEAM = {"Product": 12, "Engineering": 28, "Support": 9, "Sales": 14}


def pie_basic(s):
    data = BROWSERS if s.charts.dataset == "browsers" else PAYMENTS
    yield ToggleGroup(ChartsState.dataset, [("browsers", "Browsers"), ("payments", "Payments")], required=True)
    yield PieChart(data, legend=True, label="Share by category")


def pie_donut(s):
    total = sum(PAYMENTS.values())
    center = (f"{total:,}", "payments") if s.charts.donut else None
    yield PieChart(PAYMENTS, donut=s.charts.donut, center=center, legend=True, label="Payment methods")
    yield Switch(ChartsState.donut, "Donut")


def pie_team(s):
    yield PieChart(TEAM, donut=True, center=(str(sum(TEAM.values())), "people"), label="Team by area")


@docs("charts", "PieChart")
def pie_chart(s):
    yield page(
        "PieChart",
        "Pie (or donut) with proportional slices and a tooltip. Hover a slice to see its value.",
        demo(pie_basic, "Default", "A map of name to value.", width=22),
        demo(pie_donut, "Donut with total", "`donut=True` opens the middle; `center` writes in it.", width=22),
        demo(pie_team, "Donut without legend", width=22),
        props={
            "data": "Map of name to value, or list of `(name, value)`.",
            "donut": "Opens the middle.",
            "center": 'Middle text: `"1,125"` or `("1,125", "Visitors")`.',
            "legend": "Shows the legend.",
            "label": "Description for screen readers.",
        },
    )
