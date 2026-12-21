"""The LineChart page."""

from __future__ import annotations

from ardor import LineChart, Switch, Text

from ...components import demo, page
from ...registry import docs
from .samples import HALF_YEAR, MONTHS, WIDE, chosen, picked
from .state import ChartsState

SALES = {
    "Revenue": (18, 22, 19, 27, 31, 29, 35, 38, 36, 42, 47, 52),
    "Cost": (12, 13, 12, 15, 17, 16, 18, 19, 19, 21, 22, 24),
}


def line_basic(s):
    yield LineChart(
        SALES, MONTHS, legend=True, smooth=s.charts.smooth, y_axis=s.charts.y_axis, label="Revenue and cost in 2026"
    )
    yield Switch(ChartsState.smooth, "Smooth curves")
    yield Switch(ChartsState.y_axis, "Value labels")


def line_wide(s):
    yield LineChart({"Revenue": SALES["Revenue"]}, MONTHS, aspect=4, label="Monthly revenue")


def line_single(s):
    yield LineChart({"Visits": (320, 410, 380, 520, 480, 610)}, HALF_YEAR, smooth=True, label="Visits")


def line_compare(s):
    series = {"This year": SALES["Revenue"], "Last year": (15, 18, 21, 22, 26, 27, 30, 33, 35, 36, 40, 44)}
    yield LineChart(
        series,
        MONTHS,
        legend=True,
        dashed=("Last year",),
        on_pick=ChartsState.pick_line,
        selected=chosen(s.charts.line_pick),
        label="Revenue against the previous year",
    )
    yield Text(picked(s.charts.line_pick), muted=True)


@docs("charts", "LineChart")
def line_chart(s):
    yield page(
        "LineChart",
        "One line per series, with a tooltip on hover and theme colors (`--chart-1` to `--chart-5`).",
        demo(
            line_basic,
            "Default",
            "The map goes from series name to list of values; `labels` names the X axis.",
            width=WIDE,
        ),
        demo(line_wide, "Shorter", "`aspect=4` (width:height) suits a full-width card.", width=WIDE),
        demo(line_single, "One smooth series", width=WIDE),
        demo(
            line_compare,
            "Compare and pick",
            "`dashed` draws a previous period light, as one more series. Click a point to pick it.",
            width=WIDE,
        ),
        props={
            "series": "Map of series name to list of values.",
            "labels": "The X axis labels, one per point.",
            "legend": "Shows the legend below.",
            "smooth": "Smooth curves that never overshoot the values.",
            "y_axis": "Value labels at the left, in the app's number format. `False` hides them.",
            "aspect": "Width:height ratio. Larger, shorter.",
            "dashed": "Names of the series drawn dashed and dimmed, like a previous period.",
            "on_pick": "`handler(state, ChartPick)` on a click or Enter on a point: series, index, label, value.",
            "selected": "`(series, index)` of the point to draw highlighted.",
            "label": "Description for screen readers.",
        },
    )
