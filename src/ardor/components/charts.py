"""Gráficos simples em SVG gerado no Python.

Só números viram coordenadas; rótulos e nomes de série passam por `html.escape` antes de entrar no markup.
As cores usam os tokens `var(--chart-1..5)`. O JS recebe o SVG pronto e o coloca num nó folha.
"""

from __future__ import annotations

import html
import math
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from ..tree import Node

_CHART_TOKENS = 5


def _number(value: Any, *, what: str) -> float:
    try:
        number = float(value)
    except TypeError, ValueError:
        raise ValueError(f"gráfico: {what} precisa ser número, veio {value!r}") from None
    if not math.isfinite(number):
        raise ValueError(f"gráfico: {what} precisa ser finito, veio {value!r}")
    return number


def _fmt(number: float) -> str:
    """Coordenada SVG curta: até duas casas, sem -0."""
    text = f"{number:.2f}".rstrip("0").rstrip(".")
    return "0" if text in {"-0", ""} else text


def _escape(text: Any) -> str:
    return html.escape(str(text))


def _svg(width: int, height: int, label: str, body: str, *, stretch: bool = False) -> str:
    """`stretch`: o SVG estica para a caixa (o traço não engrossa: vector-effect no próprio desenho)."""
    fit = ' preserveAspectRatio="none"' if stretch else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}"{fit} role="img" '
        f'aria-label="{_escape(label)}">{body}</svg>'
    )


def _sparkline(values: Sequence[Any], *, label: str, width: int = 120, height: int = 32) -> str:
    nums = [_number(value, what="valor") for value in values]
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


def _legend(series: list[tuple[str, list[float]]]) -> str:
    parts: list[str] = []
    x = 12.0
    for index, (name, _) in enumerate(series):
        color = f"var(--chart-{index % _CHART_TOKENS + 1})"
        parts.append(f'<rect x="{_fmt(x)}" y="8" width="8" height="8" rx="2" fill="{color}"/>')
        parts.append(
            f'<text x="{_fmt(x + 12)}" y="15.5" font-size="10" fill="var(--foreground)">{_escape(name)}</text>'
        )
        x += 32 + 6 * len(name)  # largura aproximada da fonte; sem medir texto no Python
    return "".join(parts)


def _x_labels(labels: Sequence[Any], length: int, x_at: Callable[[int], float], y: float) -> list[str]:
    entries = [(index, text) for index, text in enumerate(labels) if index < length]
    if not entries:
        return []
    stride = max(1, math.ceil(len(entries) / 8))
    return [
        f'<text x="{_fmt(x_at(index))}" y="{_fmt(y)}" text-anchor="middle" font-size="10" '
        f'fill="var(--muted-foreground)">{_escape(text)}</text>'
        for index, text in entries[::stride]
    ]


def _line(
    series: Mapping[str, Sequence[Any]], labels: Sequence[Any], *, label: str, width: int = 480, height: int = 220
) -> str:
    left, right, top, bottom = 12.0, 12.0, 26.0, 24.0
    clean = [(str(name), [_number(v, what=f"série {name!r}") for v in values]) for name, values in series.items()]
    length = max((len(values) for _, values in clean), default=0)
    all_values = [value for _, values in clean for value in values]
    legend = _legend(clean)
    if length == 0 or not all_values:
        return _svg(width, height, label, legend)
    low, high = min(all_values), max(all_values)
    if low == high:
        low, high = low - 1.0, high + 1.0
    span = high - low
    plot_w, plot_h = width - left - right, height - top - bottom

    def x_at(index: int) -> float:
        return left + (plot_w / 2 if length == 1 else plot_w * index / (length - 1))

    def y_at(value: float) -> float:
        return top + (1 - (value - low) / span) * plot_h

    baseline = (
        f'<line x1="{_fmt(left)}" y1="{_fmt(top + plot_h)}" x2="{_fmt(width - right)}" '
        f'y2="{_fmt(top + plot_h)}" stroke="var(--border)" stroke-width="1"/>'
    )
    parts = [baseline]
    for index, (_, values) in enumerate(clean):
        if not values:
            continue
        color = f"var(--chart-{index % _CHART_TOKENS + 1})"
        if len(values) == 1:
            parts.append(f'<circle cx="{_fmt(x_at(0))}" cy="{_fmt(y_at(values[0]))}" r="3" fill="{color}"/>')
        else:
            coords = " ".join(f"{_fmt(x_at(i))},{_fmt(y_at(v))}" for i, v in enumerate(values))
            parts.append(
                f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="2" '
                'stroke-linecap="round" stroke-linejoin="round"/>'
            )
    parts.extend(_x_labels(labels, length, x_at, top + plot_h + 14))
    return _svg(width, height, label, legend + "".join(parts))


def _bars(data: Sequence[tuple[Any, Any]], *, label: str, width: int = 480, height: int = 220) -> str:
    entries = [(_escape(name), _number(value, what=f"barra {name!r}")) for name, value in data]
    if not entries:
        return _svg(width, height, label, "")
    left, right, top, bottom = 12.0, 12.0, 12.0, 26.0
    plot_w, plot_h = width - left - right, height - top - bottom
    low = min(0.0, *(value for _, value in entries))
    high = max(0.0, *(value for _, value in entries))
    if low == high:
        high = low + 1.0
    span = high - low

    def y_at(value: float) -> float:
        return top + (1 - (value - low) / span) * plot_h

    zero = y_at(0.0)
    slot = plot_w / len(entries)
    bar_w = min(slot * 0.7, 48.0)
    stride = max(1, math.ceil(len(entries) / 12))
    parts = [
        (
            f'<line x1="{_fmt(left)}" y1="{_fmt(zero)}" x2="{_fmt(width - right)}" '
            f'y2="{_fmt(zero)}" stroke="var(--border)" stroke-width="1"/>'
        )
    ]
    for index, (name, value) in enumerate(entries):
        center = left + slot * (index + 0.5)
        y = y_at(value)
        top_y = min(y, zero)
        bar_h = max(max(y, zero) - top_y, 1.0 if value != 0 else 0.0)
        parts.append(
            f'<rect x="{_fmt(center - bar_w / 2)}" y="{_fmt(top_y)}" width="{_fmt(bar_w)}" height="{_fmt(bar_h)}" '
            f'rx="2" fill="var(--chart-2)"><title>{name}: {_fmt(value)}</title></rect>'
        )
        if index % stride == 0:
            parts.append(
                f'<text x="{_fmt(center)}" y="{_fmt(height - 8)}" text-anchor="middle" font-size="10" '
                f'fill="var(--muted-foreground)">{name}</text>'
            )
    return _svg(width, height, label, "".join(parts))


class Sparkline(Node):
    """Linha compacta sem eixos: `Sparkline([3, 5, 4, 8])`."""

    kind = "chart"

    def __init__(self, values: Sequence[Any], *, label: str = "Sparkline", **props: Any) -> None:
        super().__init__(svg=_sparkline(values, label=label), chart="sparkline", **props)


class LineChart(Node):
    """Linhas por série: `LineChart({"Receita": (10, 12, 9), "Custo": (5, 6, 7)}, labels=("Jan", "Fev", "Mar"))`."""

    kind = "chart"

    def __init__(
        self,
        series: Mapping[str, Sequence[Any]],
        labels: Sequence[Any] = (),
        *,
        label: str = "Gráfico de linhas",
        **props: Any,
    ) -> None:
        super().__init__(svg=_line(series, labels, label=label), chart="line", **props)


class BarChart(Node):
    """Barras verticais: `BarChart([("Jan", 4), ("Fev", 7)])`."""

    kind = "chart"

    def __init__(self, data: Sequence[tuple[Any, Any]], *, label: str = "Gráfico de barras", **props: Any) -> None:
        super().__init__(svg=_bars(data, label=label), chart="bar", **props)
