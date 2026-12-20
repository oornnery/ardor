"""SVG charts generated in Python, in the shadcn/ui charts style (no JS library).

Only numbers become coordinates; labels and names go through `html.escape` before entering the markup.
Series use `var(--chart-1..5)`. The SVG goes ready into a leaf node; the tooltip is the only JS and reads the
`data-tip` attribute of each column/slice (`[title, [[name, value, color 1..5], ...]]`).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from ...tree import Node
from ._cartesian import _bars, _line_area, _sparkline
from ._core import Center
from ._round import _pie, _radial

# ---------------------------------------------------------------- componentes


class Sparkline(Node):
    """Compact line without axes: `Sparkline([3, 5, 4, 8])`."""

    kind = "chart"

    def __init__(self, values: Sequence[Any], *, label: str = "Sparkline", **props: Any) -> None:
        super().__init__(svg=_sparkline(values, label=label), chart="sparkline", **props)


class LineChart(Node):
    """Lines, one per series: `LineChart({"Revenue": (10, 12, 9), "Cost": (5, 6, 7)}, labels=("Jan", "Feb", "Mar"))`.

    `legend=True` shows the legend; `smooth=True` smooths the curves; `aspect=4` makes the chart shorter
    (width:height, default 2), for full-width cards.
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
        label: str = "Line chart",
        **props: Any,
    ) -> None:
        svg = _line_area(
            series, labels, label=label, legend=legend, area=False, stacked=False, smooth=smooth, aspect=aspect
        )
        super().__init__(svg=svg, chart="line", **props)


class AreaChart(Node):
    """Areas with gradient, one per series: `AreaChart({"Desktop": (186, 305)}, labels=("Jan", "Feb"))`.

    `stacked=True` stacks the series (non-negative values); `smooth=False` uses straight segments; `aspect=`
    as in `LineChart`.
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
        label: str = "Area chart",
        **props: Any,
    ) -> None:
        svg = _line_area(
            series, labels, label=label, legend=legend, area=True, stacked=stacked, smooth=smooth, aspect=aspect
        )
        super().__init__(svg=svg, chart="area", **props)


class BarChart(Node):
    """Bars. One series: `BarChart([("Jan", 4), ("Feb", 7)])`. Several: `BarChart({"A": (1, 2), "B": (3, 4)},
    labels=("Jan", "Feb"))`. `horizontal=True` lays the bars down; `stacked=True` stacks the series;
    `aspect=` as in `LineChart` (upright bars)."""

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
        label: str = "Bar chart",
        **props: Any,
    ) -> None:
        if not isinstance(data, Mapping):
            labels, data = [name for name, _ in data], {"": [value for _, value in data]}
        svg = _bars(data, labels, label=label, legend=legend, horizontal=horizontal, stacked=stacked, aspect=aspect)
        super().__init__(svg=svg, chart="bar", **props)


class PieChart(Node):
    """Pie: `PieChart({"Chrome": 275, "Safari": 200})`. `donut=True` opens the hole, where `center`
    writes a text (`"1.125"` or `("1.125", "Visitors")`)."""

    kind = "chart"

    def __init__(
        self,
        data: Mapping[str, Any] | Sequence[tuple[Any, Any]],
        *,
        donut: bool = False,
        center: Center = None,
        legend: bool = False,
        label: str = "Pie chart",
        **props: Any,
    ) -> None:
        svg = _pie(data, label=label, donut=donut, center=center, legend=legend)
        super().__init__(svg=svg, chart="pie", **props)


class RadialChart(Node):
    """Radial progress: `RadialChart(72)` (single ring, shows "72%") or `RadialChart({"A": 60, "B": 30})`
    (up to 5 concentric rings). `maximum` is the value of the full ring."""

    kind = "chart"

    def __init__(
        self,
        data: Mapping[str, Any] | float,
        *,
        maximum: float = 100,
        center: Center = None,
        legend: bool = False,
        label: str = "Radial chart",
        **props: Any,
    ) -> None:
        if not maximum > 0:
            raise ValueError(f"RadialChart: maximum must be positive, got {maximum!r}")
        svg = _radial(data, maximum=float(maximum), label=label, center=center, legend=legend)
        super().__init__(svg=svg, chart="radial", **props)
