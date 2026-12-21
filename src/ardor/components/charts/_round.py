"""SVG geometry for pie, donut and radial."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

from ...l10n import format_percent, t
from ._core import (
    _COLORS,
    _PIE,
    NO_PICK,
    Center,
    _color,
    _escape,
    _fmt,
    _legend,
    _legend_h,
    _number,
    _Picker,
    _svg,
    _text,
    _tip,
)

SHARE_DIGITS = (0, 2)  # a share shows up to two decimals, none when whole

# ---------------------------------------------------------------- pizza e radial


def _point(radius: float, angle: float) -> tuple[float, float]:
    """Point on the circle: angle 0 is the top, increasing clockwise."""
    return _PIE / 2 + radius * math.sin(angle), _PIE / 2 - radius * math.cos(angle)


def _slice(outer: float, inner: float, start: float, end: float) -> str:
    large = int(end - start > math.pi)
    x0, y0 = _point(outer, start)
    x1, y1 = _point(outer, end)
    arc = f"M{_fmt(x0)},{_fmt(y0)}A{_fmt(outer)},{_fmt(outer)} 0 {large} 1 {_fmt(x1)},{_fmt(y1)}"
    if not inner:
        return f"{arc}L{_fmt(_PIE / 2)},{_fmt(_PIE / 2)}Z"
    x2, y2 = _point(inner, end)
    x3, y3 = _point(inner, start)
    return f"{arc}L{_fmt(x2)},{_fmt(y2)}A{_fmt(inner)},{_fmt(inner)} 0 {large} 0 {_fmt(x3)},{_fmt(y3)}Z"


def _center(center: Center) -> str:
    if not center:
        return ""
    big, small = (center, "") if isinstance(center, str) else center
    mid = _PIE / 2
    caption = (
        f'<text class="caption" x="{_fmt(mid)}" y="{_fmt(mid + 20)}" text-anchor="middle">{_escape(small)}</text>'
        if small
        else ""
    )
    return (
        f'<text class="big" x="{_fmt(mid)}" y="{_fmt(mid + (2 if small else 10))}" text-anchor="middle">'
        f"{_escape(big)}</text>{caption}"
    )


def _pairs(data: Mapping[str, Any] | Sequence[tuple[Any, Any]], what: str) -> list[tuple[str, float]]:
    items = data.items() if isinstance(data, Mapping) else data
    pairs = [(str(name), _number(value, what=f"{what} {name!r}")) for name, value in items]
    if any(value < 0 for _, value in pairs):
        raise ValueError(f"chart: {what} does not accept negative values")
    return pairs


def _pie(
    data: Mapping[str, Any] | Sequence[tuple[Any, Any]],
    *,
    label: str,
    donut: bool,
    center: Center,
    legend: bool,
    pick: _Picker = NO_PICK,
) -> str:
    pairs = _pairs(data, "slice")
    total = sum(value for _, value in pairs)
    names = [name for name, _ in pairs] if legend else []
    height = _PIE + _legend_h(names, _PIE)
    if total <= 0:
        return _svg(_PIE, height, label, "")
    outer, inner = _PIE / 2 - 2, (_PIE / 2 - 2) * 0.62 if donut else 0.0
    angle, parts = 0.0, []
    for k, (name, value) in enumerate(pairs):
        if value <= 0:
            continue
        end = angle + 2 * math.pi * value / total
        d = _slice(outer, inner, angle, min(end, angle + 2 * math.pi - 1e-4))
        tip = _tip("", [(name, value, k)], focus=not pick.on)
        parts.append(f'<path class="slice" d="{d}" fill="{_color(k)}" {tip} {pick.attrs("", k, name, value)}/>')
        angle = end
    body = "".join(parts) + (_center(center) if donut else "") + (_legend(names, _PIE, height) if names else "")
    share = "; ".join(
        f"{name} {_text(value)} ({format_percent(100 * value / total, digits=SHARE_DIGITS)})"
        for name, value in pairs[:8]
    )
    return _svg(_PIE, height, f"{label}. {share}", body, picked=pick.selected is not None)


def _ring(index: int, radius: float, thick: float, fraction: float) -> str:
    """Track (`--muted`) and progress arc of a ring."""
    mid = _fmt(_PIE / 2)
    track = (
        f'<circle cx="{mid}" cy="{mid}" r="{_fmt(radius)}" fill="none" stroke="var(--muted)" '
        f'stroke-width="{_fmt(thick)}"/>'
    )
    if fraction <= 0:
        return track
    d = _slice(radius, 0, 0, min(2 * math.pi * fraction, 2 * math.pi - 1e-4)).split("L")[0]  # arc only
    return track + (
        f'<path class="ring-arc" d="{d}" fill="none" stroke="{_color(index)}" stroke-width="{_fmt(thick)}" '
        'stroke-linecap="round"/>'
    )


def _ring_pairs(data: Mapping[str, Any] | float) -> list[tuple[str, float]]:
    return _pairs(data, "ring") if isinstance(data, Mapping) else [("", _number(data, what="value"))]


def _radial(
    data: Mapping[str, Any] | float,
    *,
    maximum: float,
    label: str,
    center: Center,
    legend: bool,
    pick: _Picker = NO_PICK,
) -> str:
    single = not isinstance(data, Mapping)
    pairs = _ring_pairs(data)
    if not 0 < len(pairs) <= _COLORS:
        raise ValueError(f"RadialChart: from 1 to {_COLORS} rings, got {len(pairs)}")
    thick = 18.0 if len(pairs) == 1 else 14.0
    names = [name for name, _ in pairs] if legend and not single else []
    height = _PIE + _legend_h(names, _PIE)
    parts = []
    for k, (name, value) in enumerate(pairs):
        radius = _PIE / 2 - thick / 2 - 4 - k * (thick + 6)
        fraction = max(0.0, min(value / maximum, 1.0))
        track_and_arc = _ring(k, radius, thick, fraction)
        tip = _tip("", [(name, value, k)], focus=not pick.on)
        parts.append(f'<g class="ring" {tip} {pick.attrs("", k, name, value)}>{track_and_arc}</g>')
    if single and center is None:
        center = format_percent(100 * pairs[0][1] / maximum, digits=SHARE_DIGITS)
    body = "".join(parts) + _center(center) + (_legend(names, _PIE, height) if names else "")
    spoken = "; ".join(
        t("chart.of", name=name or t("chart.value"), value=_text(value), max=_text(maximum)) for name, value in pairs
    )
    return _svg(_PIE, height, f"{label}. {spoken}", body, picked=pick.selected is not None)
