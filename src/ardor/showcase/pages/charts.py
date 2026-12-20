"""Charts: Sparkline, LineChart, AreaChart, BarChart, PieChart and RadialChart."""

from __future__ import annotations

from ardor import (
    AreaChart,
    BarChart,
    Column,
    LineChart,
    PieChart,
    RadialChart,
    Row,
    Slider,
    Sparkline,
    State,
    Switch,
    Text,
    ToggleGroup,
)

from ..kit import demo, page
from ..registry import docs

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
SALES = {
    "Revenue": (18, 22, 19, 27, 31, 29, 35, 38, 36, 42, 47, 52),
    "Cost": (12, 13, 12, 15, 17, 16, 18, 19, 19, 21, 22, 24),
}
VISITORS = {
    "Desktop": (186, 305, 237, 273, 209, 314),
    "Mobile": (80, 200, 120, 190, 130, 140),
    "Tablet": (34, 52, 41, 48, 39, 60),
}
HALF_YEAR = MONTHS[:6]
PERIODS = [("3m", "3 months"), ("6m", "6 months")]
BROWSERS = {"Chrome": 275, "Safari": 200, "Firefox": 187, "Edge": 173, "Other": 90}
PAYMENTS = {"Card": 540, "Transfer": 320, "Cash": 140}
TEAM = {"Product": 12, "Engineering": 28, "Support": 9, "Sales": 14}
RINGS = {"Sales": 82, "Support": 64, "Product": 45}
SEATS = (
    ("North", 420),
    ("South", 380),
    ("East", 295),
    ("West", 240),
    ("Center", 180),
)
REGIONS = {"Planned": (400, 350, 300, 250), "Actual": (420, 380, 295, 240)}
QUARTERS = ("North", "South", "East", "West")
WIDE = 36  # rem: a comfortable width for a chart


class ChartsState(State):
    smooth: bool = False
    period: str | None = "6m"
    stacked: bool = True
    horizontal: bool = False
    donut: bool = True
    goal: int = 72
    metric: str | None = "orders"
    ranking: str | None = "all"
    dataset: str | None = "browsers"


# ---------------------------------------------------------------- Sparkline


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


# ---------------------------------------------------------------- LineChart


def line_basic(s):
    yield LineChart(SALES, MONTHS, legend=True, smooth=s.charts.smooth, label="Revenue and cost in 2026")
    yield Switch(ChartsState.smooth, "Smooth curves")


def line_wide(s):
    yield LineChart({"Revenue": SALES["Revenue"]}, MONTHS, aspect=4, label="Monthly revenue")


def line_single(s):
    yield LineChart({"Visits": (320, 410, 380, 520, 480, 610)}, HALF_YEAR, smooth=True, label="Visits")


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
        props={
            "series": "Map of series name to list of values.",
            "labels": "The X axis labels, one per point.",
            "legend": "Shows the legend below.",
            "smooth": "Smooth curves that never overshoot the values.",
            "aspect": "Width:height ratio. Larger, shorter.",
            "label": "Description for screen readers.",
        },
    )


# ---------------------------------------------------------------- AreaChart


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
        props={
            "series": "Map of series name to list of values.",
            "labels": "The X axis labels.",
            "stacked": "Stacks the series.",
            "smooth": "Smooth curves (default) or straight segments.",
            "legend": "Shows the legend.",
            "aspect": "Width:height ratio.",
            "label": "Description for screen readers.",
        },
    )


# ---------------------------------------------------------------- BarChart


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


# ---------------------------------------------------------------- PieChart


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


# ---------------------------------------------------------------- RadialChart


def radial_basic(s):
    yield RadialChart(s.charts.goal, label="Quarter goal")
    yield Slider(ChartsState.goal, min=0, max=100, label="Goal progress")


def radial_rings(s):
    yield RadialChart(RINGS, legend=True, label="Goals by area")


def radial_max(s):
    yield RadialChart({"Raised": 8400}, maximum=12000, center=("$8.4k", "of $12k"), label="Fundraising")


@docs("charts", "RadialChart")
def radial_chart(s):
    yield page(
        "RadialChart",
        "Progress as a ring: one value, or up to five concentric rings.",
        demo(radial_basic, "Default", "A number becomes a ring with the percentage in the middle.", width=18),
        demo(radial_rings, "Several rings", "A map of name to value, one ring per item.", width=18),
        demo(radial_max, "Another scale and center text", "`maximum` is the value of the full ring.", width=18),
        props={
            "data": "A number, or a map of name to value (up to five).",
            "maximum": "The value of the full ring.",
            "center": "Middle text.",
            "legend": "Shows the legend.",
            "label": "Description for screen readers.",
        },
    )
