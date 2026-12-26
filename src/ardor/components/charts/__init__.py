"""SVG charts generated in Python, in the shadcn/ui charts style (no JS library).

Only numbers become coordinates; labels and names go through `html.escape` before entering the markup.
Series use `var(--chart-1..5)`. The SVG goes ready into a leaf node; the tooltip is the only JS and reads the
`data-tip` attribute of each column/slice (`[title, [[name, value, color 1..5], ...]]`).
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from typing import Any

from ...l10n import pick as _label
from ...tree import Node
from ._cartesian import _bars, _line_area, _sparkline
from ._core import Center, ChartPick, ValueFormat, _marks, _marks_cartesian, _pick_event, _picker
from ._export import chart_svg, export_chart
from ._round import _pairs, _pie, _radial, _ring_pairs

__all__ = [
    "AreaChart",
    "BarChart",
    "ChartPick",
    "LineChart",
    "PieChart",
    "RadialChart",
    "Sparkline",
    "ValueFormat",
    "chart_svg",
    "export_chart",
]


# ---------------------------------------------------------------- componentes


class Sparkline(Node):
    """Compact line without axes: `Sparkline([3, 5, 4, 8])`."""

    kind = "chart"

    def __init__(self, values: Sequence[Any], *, label: str | None = None, **props: Any) -> None:
        super().__init__(svg=_sparkline(values, label=_label(label, "chart.sparkline")), chart="sparkline", **props)


class LineChart(Node):
    """Lines, one per series: `LineChart({"Revenue": (10, 12, 9), "Cost": (5, 6, 7)}, labels=("Jan", "Feb", "Mar"))`.

    `legend=True` shows the legend; `smooth=True` smooths the curves; `aspect=4` makes the chart shorter
    (width:height, default 2), for full-width cards. `dashed=("Previous",)` draws those series dashed and dimmed:
    a comparison with the previous period is one more series, with its own legend entry and tooltip line.
    `y_axis=False` hides the value labels at the left (shown by default). `format` writes the values in the axis, the
    tooltip and the text for screen readers: `"number"` (the default), `"money"` or `"percent"` (12.5 is 12.5%), all
    in the app's locale, or a function from the number to its text. The same on every chart.
    `None` is a missing sample: the line breaks there (no point, no tooltip line). `on_pick` and `selected`:
    see `BarChart`.
    """

    kind = "chart"

    def __init__(
        self,
        series: Mapping[str, Sequence[Any]],
        labels: Sequence[Any] = (),
        *,
        legend: bool = False,
        smooth: bool = False,
        aspect: float = 2.0,
        dashed: Collection[str] = (),
        y_axis: bool = True,
        format: ValueFormat | None = None,
        on_pick: Callable[..., Any] | None = None,
        selected: tuple[str, int] | None = None,
        label: str | None = None,
        **props: Any,
    ) -> None:
        marks = _marks_cartesian(series, labels)
        pick = _picker(marks, on_pick, selected, format)
        svg = _line_area(
            series,
            labels,
            label=_label(label, "chart.line"),
            legend=legend,
            area=False,
            stacked=False,
            smooth=smooth,
            aspect=aspect,
            dashed=dashed,
            pick=pick,
            y_axis=y_axis,
        )
        super().__init__(svg=svg, chart="line", **props)
        self.on("pick", on_pick, clean=_pick_event(marks))


class AreaChart(Node):
    """Areas with gradient, one per series: `AreaChart({"Desktop": (186, 305)}, labels=("Jan", "Feb"))`.

    `stacked=True` stacks the series (non-negative values; a `None` counts as 0 in the stack and breaks that
    series' area); `smooth=False` uses straight segments; `aspect=`, `dashed=`, `y_axis=` and `None` gaps as in
    `LineChart`; `on_pick` and `selected`: see `BarChart`.
    """

    kind = "chart"

    def __init__(
        self,
        series: Mapping[str, Sequence[Any]],
        labels: Sequence[Any] = (),
        *,
        stacked: bool = False,
        smooth: bool = True,
        legend: bool = False,
        aspect: float = 2.0,
        dashed: Collection[str] = (),
        y_axis: bool = True,
        format: ValueFormat | None = None,
        on_pick: Callable[..., Any] | None = None,
        selected: tuple[str, int] | None = None,
        label: str | None = None,
        **props: Any,
    ) -> None:
        marks = _marks_cartesian(series, labels)
        pick = _picker(marks, on_pick, selected, format)
        svg = _line_area(
            series,
            labels,
            label=_label(label, "chart.area"),
            legend=legend,
            area=True,
            stacked=stacked,
            smooth=smooth,
            aspect=aspect,
            dashed=dashed,
            pick=pick,
            y_axis=y_axis,
        )
        super().__init__(svg=svg, chart="area", **props)
        self.on("pick", on_pick, clean=_pick_event(marks))


class BarChart(Node):
    """Bars. One series: `BarChart([("Jan", 4), ("Feb", 7)])`. Several: `BarChart({"A": (1, 2), "B": (3, 4)},
    labels=("Jan", "Feb"))`. `horizontal=True` lays the bars down; `stacked=True` stacks the series;
    `aspect=`, `dashed=`, `format=` and `y_axis=` as in `LineChart` (upright bars; a dashed series is a light bar with
    a dashed edge; horizontal bars have no value labels). A `None` value is no bar.

    Click or Enter on a bar calls `on_pick(state, ChartPick(series, index, label, value))`, looked up in the
    chart's own data (`series` is "" for a one-series chart; the page never sends label or value). The arrow keys
    move between the marks; they get a pointer cursor and a name ("March, Revenue: 1.200") only with `on_pick`.
    `selected=(series, index)` draws that mark highlighted, for a drill-down. The same on every chart.
    `chart_svg(chart)` and `export_chart(key)` turn a chart into a standalone SVG or a PNG file."""

    kind = "chart"

    def __init__(
        self,
        data: Mapping[str, Sequence[Any]] | Sequence[tuple[Any, Any]],
        labels: Sequence[Any] = (),
        *,
        horizontal: bool = False,
        stacked: bool = False,
        legend: bool = False,
        aspect: float = 2.0,
        dashed: Collection[str] = (),
        y_axis: bool = True,
        format: ValueFormat | None = None,
        on_pick: Callable[..., Any] | None = None,
        selected: tuple[str, int] | None = None,
        label: str | None = None,
        **props: Any,
    ) -> None:
        if not isinstance(data, Mapping):
            labels, data = [name for name, _ in data], {"": [value for _, value in data]}
        marks = _marks_cartesian(data, labels)
        pick = _picker(marks, on_pick, selected, format)
        svg = _bars(
            data,
            labels,
            label=_label(label, "chart.bar"),
            legend=legend,
            horizontal=horizontal,
            stacked=stacked,
            aspect=aspect,
            dashed=dashed,
            pick=pick,
            y_axis=y_axis,
        )
        super().__init__(svg=svg, chart="bar", **props)
        self.on("pick", on_pick, clean=_pick_event(marks))


class PieChart(Node):
    """Pie: `PieChart({"Chrome": 275, "Safari": 200})`. `donut=True` opens the hole, where `center`
    writes a text (`"1.125"` or `("1.125", "Visitors")`). `on_pick` and `selected` as in `BarChart`: a slice is
    `ChartPick("", index, name, value)`."""

    kind = "chart"

    def __init__(
        self,
        data: Mapping[str, Any] | Sequence[tuple[Any, Any]],
        *,
        donut: bool = False,
        center: Center = None,
        legend: bool = False,
        format: ValueFormat | None = None,
        on_pick: Callable[..., Any] | None = None,
        selected: tuple[str, int] | None = None,
        label: str | None = None,
        **props: Any,
    ) -> None:
        marks = _marks((("", i, name, value) for i, (name, value) in enumerate(_pairs(data, "slice"))))
        pick = _picker(marks, on_pick, selected, format)
        svg = _pie(data, label=_label(label, "chart.pie"), donut=donut, center=center, legend=legend, pick=pick)
        super().__init__(svg=svg, chart="pie", **props)
        self.on("pick", on_pick, clean=_pick_event(marks))


class RadialChart(Node):
    """Radial progress: `RadialChart(72)` (single ring, shows "72%") or `RadialChart({"A": 60, "B": 30})`
    (up to 5 concentric rings). `maximum` is the value of the full ring. With `format` (see
    `LineChart`) the centre shows the value and not the share. `on_pick` and `selected` as in `BarChart`:
    a ring is `ChartPick("", index, name, value)`."""

    kind = "chart"

    def __init__(
        self,
        data: Mapping[str, Any] | float,
        *,
        maximum: float = 100,
        center: Center = None,
        legend: bool = False,
        format: ValueFormat | None = None,
        on_pick: Callable[..., Any] | None = None,
        selected: tuple[str, int] | None = None,
        label: str | None = None,
        **props: Any,
    ) -> None:
        if not maximum > 0:
            raise ValueError(f"RadialChart: maximum must be positive, got {maximum!r}")
        marks = _marks((("", i, name, value) for i, (name, value) in enumerate(_ring_pairs(data))))
        pick = _picker(marks, on_pick, selected, format)
        svg = _radial(
            data,
            maximum=float(maximum),
            label=_label(label, "chart.radial"),
            center=center,
            legend=legend,
            pick=pick,
            share=format is None,
        )
        super().__init__(svg=svg, chart="radial", **props)
        self.on("pick", on_pick, clean=_pick_event(marks))
