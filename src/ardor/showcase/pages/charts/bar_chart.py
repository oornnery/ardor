"""The BarChart page."""

from __future__ import annotations

from ardor import BarChart, Button, Row, Switch, Text, ToggleGroup

from ...components import demo, page
from ...registry import docs
from .samples import WIDE, chosen, picked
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


def bar_pick(s):
    yield BarChart(
        REGIONS,
        QUARTERS,
        legend=True,
        on_pick=ChartsState.pick_bar,
        selected=chosen(s.charts.bar_pick),
        label="Target and result by region",
    )
    yield Text(picked(s.charts.bar_pick), muted=True)


def bar_compare(s):
    last = {"This year": (420, 380, 295, 240), "Last year": (390, 400, 270, 210)}
    yield BarChart(last, QUARTERS, legend=True, dashed=("Last year",), label="This year and last year")


def bar_export(s):
    yield BarChart(REGIONS, QUARTERS, legend=True, key="regions", label="Target and result by region")
    with Row(gap=2):
        yield Button("Save PNG", variant="outline", on_click=ChartsState.save_png)
        yield Button("Save SVG", variant="outline", on_click=ChartsState.save_svg)


@docs("charts", "BarChart")
def bar_chart(s):
    yield page(
        "BarChart",
        "Vertical or horizontal bars, of one series (list of pairs) or several (side by side or stacked).",
        demo(bar_basic, "One series", "A list of `(label, value)` is enough.", width=WIDE),
        demo(bar_groups, "Several series", "`stacked` and `horizontal` combine.", width=WIDE),
        demo(bar_horizontal, "Horizontal", "Good for long labels and rankings.", width=WIDE),
        demo(
            bar_pick,
            "Pick a bar",
            "`on_pick` gets a `ChartPick`; `selected` draws the open one. Arrow keys move, Enter picks.",
            width=WIDE,
        ),
        demo(
            bar_compare,
            "Comparison series",
            "A previous period is one more series; `dashed` draws it light, with its own legend and tooltip line.",
            width=WIDE,
        ),
        demo(
            bar_export,
            "Save as a file",
            "`export_chart(key, name=, format=, scale=, theme=)` saves a PNG or an SVG; `chart_svg` gives the text.",
            width=WIDE,
        ),
        props={
            "data": "List of `(label, value)` or map of series to values.",
            "labels": "The category labels (with several series).",
            "horizontal": "Lays the bars flat.",
            "stacked": "Stacks the series.",
            "legend": "Shows the legend.",
            "format": "How the values are written: `number`, `money`, `percent` or a function (as in `LineChart`).",
            "aspect": "Width:height ratio (vertical bars).",
            "y_axis": "Value labels at the left of upright bars (as in `LineChart`). `False` hides them.",
            "dashed": "Names of the series drawn dashed and dimmed, like a previous period.",
            "on_pick": "`handler(state, ChartPick)` on a click or Enter on a bar: series, index, label, value.",
            "selected": "`(series, index)` of the bar to draw highlighted.",
            "label": "Description for screen readers.",
        },
    )
