"""The AreaChart page."""

from __future__ import annotations

from ardor import AreaChart, Switch, Text, ToggleGroup

from ...components import demo, page
from ...registry import docs
from .samples import HALF_YEAR, WIDE, chosen, picked
from .state import ChartsState

VISITORS = {
    "Desktop": (186, 305, 237, 273, 209, 314),
    "Mobile": (80, 200, 120, 190, 130, 140),
    "Tablet": (34, 52, 41, 48, 39, 60),
}


PERIODS = [("3m", "3 months"), ("6m", "6 months")]


def area_basic(s):
    months = HALF_YEAR if s.charts.period == "6m" else HALF_YEAR[3:]
    cut = len(HALF_YEAR) - len(months)
    series = {name: values[cut:] for name, values in VISITORS.items() if name != "Tablet"}
    yield ToggleGroup(ChartsState.period, PERIODS, label="Period")
    yield AreaChart(series, months, legend=True, label="Visitors")


def area_stacked(s):
    yield AreaChart(VISITORS, HALF_YEAR, stacked=s.charts.stacked, legend=True, label="Visitors by device")
    yield Switch(ChartsState.stacked, "Stack")


def area_straight(s):
    yield AreaChart({"Orders": (12, 18, 15, 24, 21, 30)}, HALF_YEAR, smooth=False, aspect=3, label="Orders")


def area_pick(s):
    series = {"This year": VISITORS["Desktop"], "Last year": (150, 240, 220, 230, 180, 260)}
    yield AreaChart(
        series,
        HALF_YEAR,
        legend=True,
        dashed=("Last year",),
        on_pick=ChartsState.pick_area,
        selected=chosen(s.charts.area_pick),
        label="Desktop visitors against the previous year",
    )
    yield Text(picked(s.charts.area_pick), muted=True)


@docs("charts", "AreaChart")
def area_chart(s):
    yield page(
        "AreaChart",
        "Gradient areas, one per series. Stacking shows the sum and each one's share.",
        demo(area_basic, "Default", "The button changes the data; the chart is rebuilt in Python.", width=WIDE),
        demo(
            area_stacked,
            "Stacked",
            "`stacked=True` adds on top of the previous series (non-negative values only).",
            width=WIDE,
        ),
        demo(
            area_straight,
            "Straight and shorter",
            "`smooth=False` uses straight segments; `aspect=3` flattens.",
            width=WIDE,
        ),
        demo(
            area_pick,
            "Compare and pick",
            "`dashed` draws the previous period light; click a point to pick it.",
            width=WIDE,
        ),
        props={
            "series": "Map of series name to list of values.",
            "labels": "The X axis labels.",
            "dashed": "Names of the series drawn dashed and dimmed, like a previous period.",
            "on_pick": "`handler(state, ChartPick)` on a click or Enter on a point: series, index, label, value.",
            "selected": "`(series, index)` of the point to draw highlighted.",
            "stacked": "Stacks the series.",
            "smooth": "Smooth curves (default) or straight segments.",
            "legend": "Shows the legend.",
            "aspect": "Width:height ratio.",
            "format": "How the values are written: `number`, `money`, `percent` or a function (as in `LineChart`).",
            "y_axis": "Value labels at the left (as in `LineChart`). `False` hides them.",
            "label": "Description for screen readers.",
        },
    )
