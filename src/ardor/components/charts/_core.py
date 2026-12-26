"""SVG charts generated in Python, in the shadcn/ui charts style (no JS library).

Only numbers become coordinates; labels and names go through `html.escape` before entering the markup.
Series use `var(--chart-1..5)`. The SVG goes ready into a leaf node; the tooltip is the only JS and reads the
`data-tip` attribute of each column/slice (`[title, [[name, value, color 1..5], ...]]`).
"""

from __future__ import annotations

import html
import json
import math
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from typing import Any, Literal, NamedTuple

from ...l10n import format_money, format_number, format_percent, t

_COLORS = 5
_WIDTH, _HEIGHT, _PLOT = 480, 240, 200  # viewBox; the SVG scales with the container width
_CHAR = 6.4  # average character width at 12px: Python does not measure text
_PIE = 240.0

Center = str | tuple[str, str] | None
type ValueFormat = Literal["number", "money", "percent"] | Callable[[float], str]
DIGITS = (0, 2)  # a number or a share shows up to two decimals, none when whole
DASH = "6 4"  # a dashed series (the comparison one): stroke dash in screen pixels


class ChartPick(NamedTuple):
    """The mark the user picked. Python looks it up in the chart's own data: `series` is "" for a pie, a radial
    chart and a single-series bar chart; `label` is the category (or the slice or ring name)."""

    series: str
    index: int
    label: str
    value: float


def _text(number: float) -> str:
    """Value for tooltip and screen reader, in the app's locale: `1,234.5` or `1.234,5`."""
    return format_number(number, digits=DIGITS)


def _percent(number: float) -> str:
    return format_percent(number, digits=DIGITS)


FORMATS: dict[str, Callable[[float], str]] = {"number": _text, "money": format_money, "percent": _percent}


def _writer(format: ValueFormat | None) -> Callable[[float], str]:
    """What writes the values of a chart (`format=`)."""
    if callable(format):
        return lambda value: str(format(value))
    if format is not None and format not in FORMATS:
        raise ValueError(f"chart: format is one of {', '.join(FORMATS)} or a function, got {format!r}")
    return FORMATS[format or "number"]


class _Picker(NamedTuple):
    """Whether the marks can be picked (`on_pick` given), which one is drawn selected, and how a value is written."""

    on: bool = False
    selected: tuple[str, int] | None = None
    text: Callable[[float], str] = _text

    def attrs(self, series: str, index: int, label: str, value: float) -> str:
        chosen = self.selected == (series, index)
        if not self.on:
            return 'data-sel="true"' if chosen else ""
        who = ", ".join(part for part in (label, series) if part)
        spoken = f"{who}: {self.text(value)}" if who else self.text(value)
        mark = ' data-sel="true" aria-pressed="true"' if chosen else ""
        return (
            f'tabindex="0" role="button" aria-label="{_escape(spoken)}" '
            f'data-pick="{_escape(json.dumps([series, index]))}"{mark}'
        )


def _number(value: Any, *, what: str) -> float:
    try:
        number = float(value)
    except TypeError, ValueError:
        raise ValueError(f"chart: {what} must be a number, got {value!r}") from None
    if not math.isfinite(number):
        raise ValueError(f"chart: {what} must be finite, got {value!r}")
    return number


def _fmt(number: float) -> str:
    """Short SVG coordinate: up to two decimals, no -0."""
    text = f"{number:.2f}".rstrip("0").rstrip(".")
    return "0" if text in {"-0", ""} else text


def _escape(text: Any) -> str:
    return html.escape(str(text))


def _color(index: int) -> str:
    return f"var(--chart-{index % _COLORS + 1})"


NO_PICK = _Picker()


def _marks(rows: Iterable[tuple[str, int, str, float]]) -> dict[tuple[str, int], ChartPick]:
    """The marks a chart holds, by (series, index): what a pick is checked against."""
    return {(series, index): ChartPick(series, index, label, value) for series, index, label, value in rows}


def _marks_cartesian(data: Mapping[str, Sequence[Any]], labels: Sequence[Any]) -> dict[tuple[str, int], ChartPick]:
    return _marks(
        (name, i, str(labels[i]) if i < len(labels) else "", value)
        for name, values in _clean(data)
        for i, value in enumerate(values)
        if value is not None
    )


def _picker(
    marks: Mapping[tuple[str, int], ChartPick], on_pick: Any, selected: Any, format: ValueFormat | None
) -> _Picker:
    """`selected=(series, index)` must be a mark of the chart."""
    if selected is not None:
        selected = tuple(selected)
        if selected not in marks:
            raise ValueError(f"chart: selected {selected!r} is not a mark of the chart")
    return _Picker(on_pick is not None, selected, _writer(format))


def _pick_event(marks: Mapping[tuple[str, int], ChartPick]) -> Callable[[Any], ChartPick]:
    """Checks what the page sent ([series, index]) and gives the mark Python holds: label and value never come
    from the page."""

    def clean(data: Any) -> ChartPick:
        ok = isinstance(data, (list, tuple)) and len(data) == 2 and isinstance(data[0], str)
        ok = ok and isinstance(data[1], int) and not isinstance(data[1], bool)
        if not ok or (data[0], data[1]) not in marks:
            raise ValueError(f"chart: {data!r} is not a mark of the chart")
        return marks[data[0], data[1]]

    return clean


def _svg(width: float, height: float, label: str, body: str, *, stretch: bool = False, picked: bool = False) -> str:
    """`stretch`: the SVG stretches to the box (the stroke does not thicken: vector-effect on the drawing itself).
    `picked`: a mark is selected, so the others are dimmed."""
    fit = ' preserveAspectRatio="none"' if stretch else ""
    mark = ' data-picked="true"' if picked else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_fmt(width)} {_fmt(height)}"{fit} role="img" '
        f'aria-label="{_escape(label)}"{mark}>{body}</svg>'
    )


def _clean(data: Mapping[str, Sequence[Any]]) -> list[tuple[str, list[float | None]]]:
    """Each value a finite number; `None` is a missing sample (a gap in the line, no bar)."""
    return [
        (str(name), [None if v is None else _number(v, what=f"series {name!r}") for v in values])
        for name, values in data.items()
    ]


def _sample(values: Sequence[float | None], index: int) -> float | None:
    """The value at `index`; a short series and a `None` both have none."""
    return values[index] if index < len(values) else None


def _summary(label: str, series: list[tuple[str, list[float | None]]], text: Callable[[float], str]) -> str:
    """Text for screen readers: range of each series (the first five)."""
    parts = [
        t("chart.range", name=name or t("chart.values"), low=text(min(v)), high=text(max(v)))
        for name, v in ((name, [x for x in values if x is not None]) for name, values in series[:5])
        if v
    ]
    return f"{label}. " + "; ".join(parts) if parts else label


def _tip(title: str, rows: Sequence[tuple[str, float, int]], pick: _Picker) -> str:
    """Attributes of a tooltip target: keyboard focus, accessible name and the data for the JS. When its marks can be
    picked they are the ones to focus: only the data."""
    payload = [title, [[name, pick.text(value), index % _COLORS + 1] for name, value, index in rows]]
    data = f'data-tip="{_escape(json.dumps(payload))}"'
    if pick.on:
        return data
    spoken = ", ".join(f"{name} {pick.text(value)}".strip() for name, value, _ in rows)
    aria = f"{title}: {spoken}" if title else spoken
    return f'tabindex="0" role="img" {data} aria-label="{_escape(aria)}"'


# ---------------------------------------------------------------- eixos e grade


class _Box(NamedTuple):
    left: float
    top: float
    right: float
    bottom: float

    @property
    def w(self) -> float:
        return self.right - self.left

    @property
    def h(self) -> float:
        return self.bottom - self.top


class _Axis(NamedTuple):
    low: float
    high: float
    step: float

    def ratio(self, value: float) -> float:
        return (value - self.low) / (self.high - self.low)

    def ticks(self) -> list[float]:
        return [self.low + k * self.step for k in range(round((self.high - self.low) / self.step) + 1)]


def _axis(values: Sequence[float]) -> _Axis:
    """Value axis including zero with a "nice" step (4 intervals), like the Recharts default domain."""
    low, high = min(0.0, *values), max(0.0, *values)
    if high == low:
        high = low + 1.0
    raw = (high - low) / 4
    unit = 10 ** math.floor(math.log10(raw))
    step = next(m * unit for m in (1, 2, 2.5, 5, 10) if m * unit >= raw * 0.999999)
    return _Axis(math.floor(round(low / step, 9)) * step, math.ceil(round(high / step, 9)) * step, step)


def _plot(aspect: float) -> float:
    """Plot area height for the requested width:height ratio (2 gives the usual 200)."""
    return max(60.0, _WIDTH / aspect - 40)


def _layout(*, plot: float, left: float = 12.0, bottom: float = 28.0, legend: float = 0.0) -> tuple[_Box, float]:
    height = 12 + plot + bottom + legend
    return _Box(left, 12.0, _WIDTH - 12.0, 12 + plot), height


def _grid(box: _Box, axis: _Axis, *, vertical: bool = False) -> str:
    lines = []
    for tick in axis.ticks():
        at = axis.ratio(tick)
        if vertical:
            x = box.left + at * box.w
            lines.append(
                f'<line class="grid" x1="{_fmt(x)}" y1="{_fmt(box.top)}" x2="{_fmt(x)}" y2="{_fmt(box.bottom)}"/>'
            )
        else:
            y = box.bottom - at * box.h
            lines.append(
                f'<line class="grid" x1="{_fmt(box.left)}" y1="{_fmt(y)}" x2="{_fmt(box.right)}" y2="{_fmt(y)}"/>'
            )
    return "".join(lines)


def _y_room(axis: _Axis, text: Callable[[float], str]) -> float:
    """Left margin that fits the widest value label of the axis."""
    return 12.0 + _CHAR * max(len(text(tick)) for tick in axis.ticks()) + 6


def _y_labels(box: _Box, axis: _Axis, text: Callable[[float], str]) -> str:
    """Value labels at the left of each grid line (Recharts style: muted, no axis line)."""
    return "".join(
        f'<text class="tick" x="{_fmt(box.left - 8)}" y="{_fmt(box.bottom - axis.ratio(tick) * box.h)}" '
        f'text-anchor="end" dominant-baseline="central">{_escape(text(tick))}</text>'
        for tick in axis.ticks()
    )


def _x_labels(names: Sequence[str], xs: Sequence[float], y: float, room: float) -> str:
    """X axis labels; skips some when they do not all fit."""
    if not names:
        return ""
    need = max(len(name) for name in names) * _CHAR + 12
    stride = max(1, math.ceil(need * len(names) / room))
    return "".join(
        f'<text class="tick" x="{_fmt(x)}" y="{_fmt(y)}" text-anchor="middle">{_escape(name)}</text>'
        for index, (name, x) in enumerate(zip(names, xs, strict=False))
        if index % stride == 0
    )


def _legend_rows(names: Sequence[str], width: float) -> list[list[tuple[str, float]]]:
    """Wrap the legend into lines that fit the width (each item width estimated)."""
    rows: list[list[tuple[str, float]]] = []
    used = width
    for name in names:
        size = 22 + _CHAR * len(name)
        if used + size > width - 24:
            rows.append([])
            used = 0.0
        rows[-1].append((name, size))
        used += size + 10
    return rows


def _legend_h(names: Sequence[str], width: float) -> float:
    return 12 + 20 * len(_legend_rows(names, width)) if names else 0.0


def _legend(names: Sequence[str], width: float, bottom: float, dashed: Collection[str] = ()) -> str:
    """Centered legend at the bottom (up to `bottom`), with a color swatch for each series (dimmed if dashed)."""
    rows = _legend_rows(names, width)
    parts, index = [], 0
    for r, row in enumerate(rows):
        y = bottom - 20 * (len(rows) - r) + 6
        x = (width - sum(size for _, size in row) - 10 * (len(row) - 1)) / 2
        for name, size in row:
            fade = ' opacity="0.45"' if name in dashed else ""
            parts.append(
                f'<rect x="{_fmt(x)}" y="{_fmt(y - 4)}" width="8" height="8" rx="2" fill="{_color(index)}"{fade}/>'
                f'<text class="key" x="{_fmt(x + 14)}" y="{_fmt(y)}">{_escape(name)}</text>'
            )
            x += size + 10
            index += 1
    return "".join(parts)


def _dashed(series: Sequence[tuple[str, Any]], dashed: Collection[str]) -> frozenset[str]:
    """The names of the series drawn dashed and dimmed; a name that is not a series raises."""
    if isinstance(dashed, str):
        dashed = (dashed,)
    unknown = [name for name in dashed if name not in {n for n, _ in series}]
    if unknown:
        raise ValueError(f"chart: dashed names {unknown[0]!r}, which is not a series")
    return frozenset(dashed)


def _legend_names(series: Sequence[tuple[str, Any]]) -> list[str]:
    names = [name for name, _ in series]
    return names if any(names) else []
