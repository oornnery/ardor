"""SVG geometry for sparkline, lines, areas and bars."""

from __future__ import annotations

import itertools
from collections.abc import Collection, Mapping, Sequence
from typing import Any

from ._core import (
    _CHAR,
    _WIDTH,
    DASH,
    NO_PICK,
    _axis,
    _Box,
    _clean,
    _color,
    _dashed,
    _escape,
    _fmt,
    _grid,
    _layout,
    _legend,
    _legend_h,
    _legend_names,
    _number,
    _Picker,
    _plot,
    _sample,
    _summary,
    _svg,
    _tip,
    _x_labels,
    _y_labels,
    _y_room,
)

# ---------------------------------------------------------------- sparkline


def _sparkline(values: Sequence[Any], *, label: str, width: int = 120, height: int = 32) -> str:
    nums = [_number(value, what="value") for value in values]
    if not nums:
        return _svg(width, height, label, "", stretch=True)
    pad = 3.0
    low, high = min(nums), max(nums)
    span = high - low or 1.0
    if len(nums) == 1:
        points = [(width / 2, height / 2)]
    else:
        step = (width - 2 * pad) / (len(nums) - 1)
        points = [
            (pad + index * step, pad + (1 - (value - low) / span) * (height - 2 * pad))
            for index, value in enumerate(nums)
        ]
    if len(points) == 1:
        x, y = points[0]
        body = f'<circle cx="{_fmt(x)}" cy="{_fmt(y)}" r="1.5" fill="var(--chart-1)"/>'
    else:
        coords = " ".join(f"{_fmt(x)},{_fmt(y)}" for x, y in points)
        body = (
            f'<polyline points="{coords}" fill="none" stroke="var(--chart-1)" '
            'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>'
        )
    return _svg(width, height, label, body, stretch=True)


# ---------------------------------------------------------------- line and area


def _curve(points: Sequence[tuple[float, float]], smooth: bool) -> str:
    """SVG path through the points: straight or monotone curve (never overshoots the values, like Recharts
    "monotone")."""
    path = f"M{_fmt(points[0][0])},{_fmt(points[0][1])}"
    if not smooth or len(points) < 3:
        return path + "".join(f"L{_fmt(x)},{_fmt(y)}" for x, y in points[1:])
    slopes = [(y1 - y0) / (x1 - x0) for (x0, y0), (x1, y1) in itertools.pairwise(points)]
    tangents = [slopes[0]]
    tangents += [0.0 if a * b <= 0 else 2 * a * b / (a + b) for a, b in itertools.pairwise(slopes)]
    tangents.append(slopes[-1])
    for ((x0, y0), (x1, y1)), (t0, t1) in zip(itertools.pairwise(points), itertools.pairwise(tangents), strict=True):
        third = (x1 - x0) / 3
        path += (
            f"C{_fmt(x0 + third)},{_fmt(y0 + t0 * third)} {_fmt(x1 - third)},{_fmt(y1 - t1 * third)} "
            f"{_fmt(x1)},{_fmt(y1)}"
        )
    return path


def _stack(
    series: list[tuple[str, list[float | None]]], length: int, stacked: bool
) -> tuple[list[list[float]], list[list[float]]]:
    """Top and base of each series at each point; stacked adds on top of the previous one (missing = 0, so a gap
    in one series leaves the others stacked as they are). Unstacked, a gap is 0 here: it is never drawn."""
    if not stacked:
        tops = [[v or 0.0 for v in values] for _, values in series]
        return tops, [[0.0] * len(values) for values in tops]
    if any(v is not None and v < 0 for _, values in series for v in values):
        raise ValueError("chart: stacked=True needs non-negative values")
    uppers: list[list[float]] = []
    lowers: list[list[float]] = []
    run = [0.0] * length
    for _, values in series:
        top = [run[i] + (values[i] or 0.0 if i < len(values) else 0.0) for i in range(length)]
        uppers.append(top)
        lowers.append(run)
        run = top
    return uppers, lowers


def _runs(values: Sequence[float | None]) -> list[range]:
    """The stretches of consecutive samples: a gap (`None`) ends one and the next starts after it."""
    runs, start = [], None
    for i in range(len(values) + 1):
        if _sample(values, i) is not None:
            start = i if start is None else start
        elif start is not None:
            runs.append(range(start, i))
            start = None
    return runs


def _line_shapes(
    series: list[tuple[str, list[float | None]]],
    uppers: list[list[float]],
    lowers: list[list[float]],
    x_at: Any,
    y_at: Any,
    *,
    area: bool,
    smooth: bool,
    faded: Collection[int] = (),
) -> str:
    """`faded`: the series drawn dashed and dimmed (no entrance animation: its dash is the line itself).
    A gap in a series breaks its line and its area into separate segments."""
    gradients, fills, strokes = [], [], []
    for k, ((_, values), up, lo) in enumerate(zip(series, uppers, lowers, strict=True)):
        color = _color(k)
        look = (
            f'class="dash" stroke-dasharray="{DASH}" opacity="0.6"' if k in faded else 'class="stroke" pathLength="1"'
        )
        for run in _runs(values):
            top = [(x_at(i), y_at(up[i])) for i in run]
            if len(top) == 1:
                strokes.append(f'<circle cx="{_fmt(top[0][0])}" cy="{_fmt(top[0][1])}" r="3" fill="{color}"/>')
                continue
            strokes.append(
                f'<path {look} d="{_curve(top, smooth)}" fill="none" stroke="{color}" '
                'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
            )
            if area:
                back = [(x_at(i), y_at(lo[i])) for i in reversed(run)]
                shape = _curve(top, smooth) + "L" + _curve(back, smooth)[1:] + "Z"
                fade = ' opacity="0.4"' if k in faded else ""
                fills.append(f'<path class="fill" d="{shape}" fill="url(#ardor-fill-{k})"{fade}/>')
        if area:
            gradients.append(
                f'<linearGradient id="ardor-fill-{k}" x1="0" y1="0" x2="0" y2="1">'
                f'<stop offset="5%" stop-color="{color}" stop-opacity="0.8"/>'
                f'<stop offset="95%" stop-color="{color}" stop-opacity="0.1"/></linearGradient>'
            )
    defs = f"<defs>{''.join(gradients)}</defs>" if gradients else ""
    return defs + "".join(fills) + "".join(strokes)


def _columns(
    cats: Sequence[str],
    series: list[tuple[str, list[float | None]]],
    uppers: list[list[float]],
    box: _Box,
    x_at: Any,
    y_at: Any,
    pick: _Picker,
) -> str:
    """One column per point: hover/focus area, vertical cursor and a dot per series (the dots are the marks
    to pick)."""
    count = len(cats)
    step = box.w / (count - 1) if count > 1 else box.w
    parts = []
    for i, title in enumerate(cats):
        x = x_at(i)
        left = max(box.left, x - step / 2)
        right = min(box.right, x + step / 2)
        found = [(k, name, v) for k, (name, values) in enumerate(series) if (v := _sample(values, i)) is not None]
        rows = [(name, v, k) for k, name, v in found]
        dots = "".join(
            f'<circle class="dot" cx="{_fmt(x)}" cy="{_fmt(y_at(uppers[k][i]))}" r="4" fill="{_color(k)}" '
            f"{pick.attrs(name, i, title, v)}/>"
            for k, name, v in found
        )
        parts.append(
            f'<g class="col" {_tip(title, rows, pick)}>'
            f'<rect class="hit" x="{_fmt(left)}" y="{_fmt(box.top)}" width="{_fmt(right - left)}" '
            f'height="{_fmt(box.h)}" fill="none" pointer-events="all"/>'
            f'<line class="cursor" x1="{_fmt(x)}" y1="{_fmt(box.top)}" x2="{_fmt(x)}" y2="{_fmt(box.bottom)}"/>'
            f"{dots}</g>"
        )
    return "".join(parts)


def _line_area(
    data: Mapping[str, Sequence[Any]],
    labels: Sequence[Any],
    *,
    label: str,
    legend: bool,
    area: bool,
    stacked: bool,
    smooth: bool,
    aspect: float = 2.0,
    dashed: Collection[str] = (),
    pick: _Picker = NO_PICK,
    y_axis: bool = True,
) -> str:
    series = _clean(data)
    faded = _dashed(series, dashed)
    length = max((len(values) for _, values in series), default=0)
    names = _legend_names(series) if legend else []
    box, height = _layout(plot=_plot(aspect), legend=_legend_h(names, _WIDTH))
    if length == 0:
        return _svg(_WIDTH, height, label, "")
    uppers, lowers = _stack(series, length, stacked)
    axis = _axis([v for up in uppers for v in up])
    if y_axis:
        box = box._replace(left=_y_room(axis, pick.text))

    def x_at(index: int) -> float:
        return box.left + (box.w / 2 if length == 1 else box.w * index / (length - 1))

    def y_at(value: float) -> float:
        return box.bottom - axis.ratio(value) * box.h

    cats = [str(labels[i]) if i < len(labels) else "" for i in range(length)]
    body = (
        _grid(box, axis)
        + (_y_labels(box, axis, pick.text) if y_axis else "")
        + _line_shapes(
            series,
            uppers,
            lowers,
            x_at,
            y_at,
            area=area,
            smooth=smooth,
            faded={k for k, (n, _) in enumerate(series) if n in faded},
        )
        + _x_labels(cats, [x_at(i) for i in range(length)], box.bottom + 18, box.w)
        + _columns(cats, series, uppers, box, x_at, y_at, pick)
        + (_legend(names, _WIDTH, height, faded) if names else "")
    )
    return _svg(_WIDTH, height, _summary(label, series, pick.text), body, picked=pick.selected is not None)


# ---------------------------------------------------------------- barras


def _rect(c0: float, c1: float, p0: float, p1: float, *, horizontal: bool) -> tuple[float, float, float, float]:
    """x, y, width, height: `c` is the span on the category axis, `p` the one on the value axis (pixels)."""
    near, far = min(p0, p1), max(p0, p1)
    size = max(far - near, 1.0 if far != near else 0.0)
    return (near, c0, size, c1 - c0) if horizontal else (c0, near, c1 - c0, size)


def _bar_category(
    i: int,
    series: list[tuple[str, list[float | None]]],
    pos: Any,
    zero: float,
    center: float,
    thick: float,
    *,
    horizontal: bool,
    stacked: bool,
    title: str = "",
    pick: _Picker = NO_PICK,
    faded: Collection[str] = (),
) -> str:
    """The bars of one category: side by side or stacked."""
    parts = []
    gap = 4.0
    width = thick if stacked else (thick - gap * (len(series) - 1)) / len(series)
    run = 0.0
    for k, (name, values) in enumerate(series):
        if (value := _sample(values, i)) is None:
            continue
        start = center - thick / 2 + (0 if stacked else k * (width + gap))
        a, b = (pos(run), pos(run + value)) if stacked else (zero, pos(value))
        run += value
        x, y, w, h = _rect(start, start + width, a, b, horizontal=horizontal)
        edge = ' stroke="var(--card)" stroke-width="2"' if stacked else ""
        if name in faded:
            edge = f' fill-opacity="0.4" stroke="{_color(k)}" stroke-width="1.5" stroke-dasharray="4 3"'
        parts.append(
            f'<rect class="bar{" h" if horizontal else ""}" x="{_fmt(x)}" y="{_fmt(y)}" width="{_fmt(w)}" '
            f'height="{_fmt(h)}" rx="4" fill="{_color(k)}"{edge} {pick.attrs(name, i, title, value)}/>'
        )
    return "".join(parts)


def _bar_layout(cats: Sequence[str], names: Sequence[str], *, horizontal: bool, aspect: float) -> tuple[_Box, float]:
    """Plot box and total height; horizontal bars grow with the categories and leave room for their names."""
    legend = _legend_h(names, _WIDTH)
    if not horizontal:
        return _layout(plot=_plot(aspect), legend=legend)
    margin = min(16 + _CHAR * max((len(c) for c in cats), default=0), 150.0)
    return _layout(plot=max(120.0, len(cats) * 40.0), left=margin, bottom=12.0, legend=legend)


def _category_labels(cats: Sequence[str], centers: Sequence[float], box: _Box, *, horizontal: bool) -> str:
    if not horizontal:
        return _x_labels(cats, centers, box.bottom + 18, box.w)
    return "".join(
        f'<text class="tick" x="{_fmt(box.left - 10)}" y="{_fmt(c)}" text-anchor="end" '
        f'dominant-baseline="central">{_escape(name[:24])}</text>'
        for name, c in zip(cats, centers, strict=True)
    )


def _bar_axis(series: list[tuple[str, list[float | None]]], count: int, *, stacked: bool) -> Any:
    uppers, _ = _stack(series, count, stacked)
    return _axis([v for up in uppers for v in up] + [v for _, values in series for v in values if v is not None])


def _bar_column(
    series: Sequence[tuple[str, Sequence[float | None]]],
    i: int,
    title: str,
    box: _Box,
    start: float,
    slot: float,
    *,
    horizontal: bool,
    pick: _Picker,
) -> str:
    """Opening of one category's group: its tooltip and the invisible band that catches the pointer."""
    x, y, w, h = (box.left, start, box.w, slot) if horizontal else (start, box.top, slot, box.h)
    rows = [(name, v, k) for k, (name, values) in enumerate(series) if (v := _sample(values, i)) is not None]
    return (
        f'<g class="col" {_tip(title, rows, pick)}>'
        f'<rect class="band" x="{_fmt(x)}" y="{_fmt(y)}" '
        f'width="{_fmt(w)}" height="{_fmt(h)}" rx="4" fill="none" pointer-events="all"/>'
    )


def _bars(
    data: Mapping[str, Sequence[Any]],
    labels: Sequence[Any],
    *,
    label: str,
    legend: bool,
    horizontal: bool,
    stacked: bool,
    aspect: float = 2.0,
    dashed: Collection[str] = (),
    pick: _Picker = NO_PICK,
    y_axis: bool = True,
) -> str:
    series = _clean(data)
    faded = _dashed(series, dashed)
    count = max((len(values) for _, values in series), default=0)
    cats = [str(labels[i]) if i < len(labels) else "" for i in range(count)]
    names = _legend_names(series) if legend else []
    box, height = _bar_layout(cats, names, horizontal=horizontal, aspect=aspect)
    if count == 0:
        return _svg(_WIDTH, height, label, "")
    axis = _bar_axis(series, count, stacked=stacked)
    labelled = y_axis and not horizontal
    if labelled:
        box = box._replace(left=_y_room(axis, pick.text))

    def pos(value: float) -> float:
        return box.left + axis.ratio(value) * box.w if horizontal else box.bottom - axis.ratio(value) * box.h

    slot = (box.h if horizontal else box.w) / count
    origin = box.top if horizontal else box.left
    thick = min(slot * 0.7, 56.0)
    parts = [_grid(box, axis, vertical=horizontal), _y_labels(box, axis, pick.text) if labelled else ""]
    for i, title in enumerate(cats):
        center = origin + slot * (i + 0.5)
        parts.append(
            _bar_column(series, i, title, box, origin + slot * i, slot, horizontal=horizontal, pick=pick)
            + _bar_category(
                i,
                series,
                pos,
                pos(0.0),
                center,
                thick,
                horizontal=horizontal,
                stacked=stacked,
                title=title,
                pick=pick,
                faded=faded,
            )
            + "</g>"
        )
    centers = [origin + slot * (i + 0.5) for i in range(count)]
    parts.append(_category_labels(cats, centers, box, horizontal=horizontal))
    parts.append(_legend(names, _WIDTH, height, faded) if names else "")
    return _svg(_WIDTH, height, _summary(label, series, pick.text), "".join(parts), picked=pick.selected is not None)
