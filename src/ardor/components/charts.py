"""Gráficos em SVG gerado no Python, no padrão dos charts do shadcn/ui (sem biblioteca JS).

Só números viram coordenadas; rótulos e nomes passam por `html.escape` antes de entrar no markup.
As séries usam `var(--chart-1..5)`. O SVG vai pronto para um nó folha; o tooltip é o único JS e lê o
atributo `data-tip` de cada coluna/fatia (`[título, [[nome, valor, cor 1..5], ...]]`).
"""

from __future__ import annotations

import html
import itertools
import json
import math
from collections.abc import Mapping, Sequence
from typing import Any, NamedTuple

from ..tree import Node

_COLORS = 5
_WIDTH, _HEIGHT, _PLOT = 480, 240, 200  # viewBox; o SVG escala com a largura do contêiner
_CHAR = 6.4  # largura média de um caractere a 12px: o Python não mede texto
_PIE = 240.0

Center = str | tuple[str, str] | None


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


def _text(number: float) -> str:
    """Valor para tooltip e leitor de tela, no formato pt-BR (1.234,5)."""
    return f"{number:,.2f}".rstrip("0").rstrip(".").translate(str.maketrans(",.", ".,"))


def _color(index: int) -> str:
    return f"var(--chart-{index % _COLORS + 1})"


def _svg(width: float, height: float, label: str, body: str, *, stretch: bool = False) -> str:
    """`stretch`: o SVG estica para a caixa (o traço não engrossa: vector-effect no próprio desenho)."""
    fit = ' preserveAspectRatio="none"' if stretch else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_fmt(width)} {_fmt(height)}"{fit} role="img" '
        f'aria-label="{_escape(label)}">{body}</svg>'
    )


def _clean(data: Mapping[str, Sequence[Any]]) -> list[tuple[str, list[float]]]:
    return [(str(name), [_number(v, what=f"série {name!r}") for v in values]) for name, values in data.items()]


def _summary(label: str, series: list[tuple[str, list[float]]]) -> str:
    """Texto para leitor de tela: faixa de cada série (as primeiras cinco)."""
    parts = [f"{name or 'valores'}: de {_text(min(v))} a {_text(max(v))}" for name, v in series[:5] if v]
    return f"{label}. " + "; ".join(parts) if parts else label


def _tip(title: str, rows: Sequence[tuple[str, float, int]]) -> str:
    """Atributos de um alvo do tooltip: foco por teclado, nome acessível e os dados para o JS."""
    payload = [title, [[name, _text(value), index % _COLORS + 1] for name, value, index in rows]]
    spoken = ", ".join(f"{name} {_text(value)}".strip() for name, value, _ in rows)
    aria = f"{title}: {spoken}" if title else spoken
    return f'tabindex="0" role="img" data-tip="{_escape(json.dumps(payload))}" aria-label="{_escape(aria)}"'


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
    """Eixo de valores com zero incluso e passo "bonito" (4 intervalos), como o domínio padrão do Recharts."""
    low, high = min(0.0, *values), max(0.0, *values)
    if high == low:
        high = low + 1.0
    raw = (high - low) / 4
    unit = 10 ** math.floor(math.log10(raw))
    step = next(m * unit for m in (1, 2, 2.5, 5, 10) if m * unit >= raw * 0.999999)
    return _Axis(math.floor(round(low / step, 9)) * step, math.ceil(round(high / step, 9)) * step, step)


def _plot(aspect: float) -> float:
    """Altura da área de desenho para a proporção largura:altura pedida (2 dá os 200 de sempre)."""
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


def _x_labels(names: Sequence[str], xs: Sequence[float], y: float, room: float) -> str:
    """Rótulos do eixo X; pula alguns quando não cabem todos."""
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
    """Quebra a legenda em linhas que cabem na largura (largura de cada item estimada)."""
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


def _legend(names: Sequence[str], width: float, bottom: float) -> str:
    """Legenda centralizada embaixo (até `bottom`), com o quadradinho da cor de cada série."""
    rows = _legend_rows(names, width)
    parts, index = [], 0
    for r, row in enumerate(rows):
        y = bottom - 20 * (len(rows) - r) + 6
        x = (width - sum(size for _, size in row) - 10 * (len(row) - 1)) / 2
        for name, size in row:
            parts.append(
                f'<rect x="{_fmt(x)}" y="{_fmt(y - 4)}" width="8" height="8" rx="2" fill="{_color(index)}"/>'
                f'<text class="key" x="{_fmt(x + 14)}" y="{_fmt(y)}">{_escape(name)}</text>'
            )
            x += size + 10
            index += 1
    return "".join(parts)


def _legend_names(series: Sequence[tuple[str, Any]]) -> list[str]:
    names = [name for name, _ in series]
    return names if any(names) else []


# ---------------------------------------------------------------- sparkline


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


# ---------------------------------------------------------------- linha e área


def _curve(points: Sequence[tuple[float, float]], smooth: bool) -> str:
    """Caminho SVG pelos pontos: reto ou curva monotônica (não passa dos valores, como o "monotone" do Recharts)."""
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
    series: list[tuple[str, list[float]]], length: int, stacked: bool
) -> tuple[list[list[float]], list[list[float]]]:
    """Topo e base de cada série em cada ponto; empilhado soma por cima da anterior (faltando = 0)."""
    if not stacked:
        return [values for _, values in series], [[0.0] * len(values) for _, values in series]
    if any(v < 0 for _, values in series for v in values):
        raise ValueError("gráfico: stacked=True precisa de valores não negativos")
    uppers: list[list[float]] = []
    lowers: list[list[float]] = []
    run = [0.0] * length
    for _, values in series:
        top = [run[i] + (values[i] if i < len(values) else 0.0) for i in range(length)]
        uppers.append(top)
        lowers.append(run)
        run = top
    return uppers, lowers


def _line_shapes(
    uppers: list[list[float]],
    lowers: list[list[float]],
    x_at: Any,
    y_at: Any,
    *,
    area: bool,
    smooth: bool,
) -> str:
    gradients, fills, strokes = [], [], []
    for k, (up, lo) in enumerate(zip(uppers, lowers, strict=True)):
        color = _color(k)
        top = [(x_at(i), y_at(v)) for i, v in enumerate(up)]
        if len(top) == 1:
            strokes.append(f'<circle cx="{_fmt(top[0][0])}" cy="{_fmt(top[0][1])}" r="3" fill="{color}"/>')
            continue
        strokes.append(
            f'<path class="stroke" pathLength="1" d="{_curve(top, smooth)}" fill="none" stroke="{color}" '
            'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
        )
        if area:
            back = [(x_at(i), y_at(v)) for i, v in reversed(list(enumerate(lo)))]
            shape = _curve(top, smooth) + "L" + _curve(back, smooth)[1:] + "Z"
            gradients.append(
                f'<linearGradient id="ardor-fill-{k}" x1="0" y1="0" x2="0" y2="1">'
                f'<stop offset="5%" stop-color="{color}" stop-opacity="0.8"/>'
                f'<stop offset="95%" stop-color="{color}" stop-opacity="0.1"/></linearGradient>'
            )
            fills.append(f'<path class="fill" d="{shape}" fill="url(#ardor-fill-{k})"/>')
    defs = f"<defs>{''.join(gradients)}</defs>" if gradients else ""
    return defs + "".join(fills) + "".join(strokes)


def _columns(
    cats: Sequence[str],
    series: list[tuple[str, list[float]]],
    uppers: list[list[float]],
    box: _Box,
    x_at: Any,
    y_at: Any,
) -> str:
    """Uma coluna por ponto: área que recebe o mouse/foco, cursor vertical e uma bolinha por série."""
    count = len(cats)
    step = box.w / (count - 1) if count > 1 else box.w
    parts = []
    for i, title in enumerate(cats):
        x = x_at(i)
        left = max(box.left, x - step / 2)
        right = min(box.right, x + step / 2)
        rows = [(name, values[i], k) for k, (name, values) in enumerate(series) if i < len(values)]
        dots = "".join(
            f'<circle class="dot" cx="{_fmt(x)}" cy="{_fmt(y_at(uppers[k][i]))}" r="4" fill="{_color(k)}"/>'
            for k, (_, values) in enumerate(series)
            if i < len(values)
        )
        parts.append(
            f'<g class="col" {_tip(title, rows)}>'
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
) -> str:
    series = _clean(data)
    length = max((len(values) for _, values in series), default=0)
    names = _legend_names(series) if legend else []
    box, height = _layout(plot=_plot(aspect), legend=_legend_h(names, _WIDTH))
    if length == 0:
        return _svg(_WIDTH, height, label, "")
    uppers, lowers = _stack(series, length, stacked)
    axis = _axis([v for up in uppers for v in up])

    def x_at(index: int) -> float:
        return box.left + (box.w / 2 if length == 1 else box.w * index / (length - 1))

    def y_at(value: float) -> float:
        return box.bottom - axis.ratio(value) * box.h

    cats = [str(labels[i]) if i < len(labels) else "" for i in range(length)]
    body = (
        _grid(box, axis)
        + _line_shapes(uppers, lowers, x_at, y_at, area=area, smooth=smooth)
        + _x_labels(cats, [x_at(i) for i in range(length)], box.bottom + 18, box.w)
        + _columns(cats, series, uppers, box, x_at, y_at)
        + (_legend(names, _WIDTH, height) if names else "")
    )
    return _svg(_WIDTH, height, _summary(label, series), body)


# ---------------------------------------------------------------- barras


def _rect(c0: float, c1: float, p0: float, p1: float, *, horizontal: bool) -> tuple[float, float, float, float]:
    """x, y, largura, altura: `c` é o intervalo no eixo das categorias, `p` o do eixo dos valores (pixels)."""
    near, far = min(p0, p1), max(p0, p1)
    size = max(far - near, 1.0 if far != near else 0.0)
    return (near, c0, size, c1 - c0) if horizontal else (c0, near, c1 - c0, size)


def _bar_category(
    i: int,
    series: list[tuple[str, list[float]]],
    pos: Any,
    zero: float,
    center: float,
    thick: float,
    *,
    horizontal: bool,
    stacked: bool,
) -> str:
    """As barras de uma categoria: lado a lado ou empilhadas."""
    parts = []
    gap = 4.0
    width = thick if stacked else (thick - gap * (len(series) - 1)) / len(series)
    run = 0.0
    for k, (_, values) in enumerate(series):
        if i >= len(values):
            continue
        start = center - thick / 2 + (0 if stacked else k * (width + gap))
        a, b = (pos(run), pos(run + values[i])) if stacked else (zero, pos(values[i]))
        run += values[i]
        x, y, w, h = _rect(start, start + width, a, b, horizontal=horizontal)
        edge = ' stroke="var(--card)" stroke-width="2"' if stacked else ""
        parts.append(
            f'<rect class="bar{" h" if horizontal else ""}" x="{_fmt(x)}" y="{_fmt(y)}" width="{_fmt(w)}" '
            f'height="{_fmt(h)}" rx="4" fill="{_color(k)}"{edge}/>'
        )
    return "".join(parts)


def _bars(
    data: Mapping[str, Sequence[Any]],
    labels: Sequence[Any],
    *,
    label: str,
    legend: bool,
    horizontal: bool,
    stacked: bool,
    aspect: float = 2.0,
) -> str:
    series = _clean(data)
    count = max((len(values) for _, values in series), default=0)
    cats = [str(labels[i]) if i < len(labels) else "" for i in range(count)]
    names = _legend_names(series) if legend else []
    margin = min(16 + _CHAR * max((len(c) for c in cats), default=0), 150.0)
    if horizontal:
        box, height = _layout(plot=max(120.0, count * 40.0), left=margin, bottom=12.0, legend=_legend_h(names, _WIDTH))
    else:
        box, height = _layout(plot=_plot(aspect), legend=_legend_h(names, _WIDTH))
    if count == 0:
        return _svg(_WIDTH, height, label, "")
    uppers, _ = _stack(series, count, stacked)
    axis = _axis([v for up in uppers for v in up] + [v for _, values in series for v in values])

    def pos(value: float) -> float:
        return box.left + axis.ratio(value) * box.w if horizontal else box.bottom - axis.ratio(value) * box.h

    slot = (box.h if horizontal else box.w) / count
    origin = box.top if horizontal else box.left
    thick = min(slot * 0.7, 56.0)
    parts = [_grid(box, axis, vertical=horizontal)]
    for i, title in enumerate(cats):
        center = origin + slot * (i + 0.5)
        band = (box.left, origin + slot * i, box.w, slot) if horizontal else (origin + slot * i, box.top, slot, box.h)
        rows = [(name, values[i], k) for k, (name, values) in enumerate(series) if i < len(values)]
        parts.append(
            f'<g class="col" {_tip(title, rows)}><rect class="band" x="{_fmt(band[0])}" y="{_fmt(band[1])}" '
            f'width="{_fmt(band[2])}" height="{_fmt(band[3])}" rx="4" fill="none" pointer-events="all"/>'
            + _bar_category(i, series, pos, pos(0.0), center, thick, horizontal=horizontal, stacked=stacked)
            + "</g>"
        )
    centers = [origin + slot * (i + 0.5) for i in range(count)]
    if horizontal:
        parts += [
            f'<text class="tick" x="{_fmt(box.left - 10)}" y="{_fmt(c)}" text-anchor="end" '
            f'dominant-baseline="central">{_escape(name[:24])}</text>'
            for name, c in zip(cats, centers, strict=True)
        ]
    else:
        parts.append(_x_labels(cats, centers, box.bottom + 18, box.w))
    parts.append(_legend(names, _WIDTH, height) if names else "")
    return _svg(_WIDTH, height, _summary(label, series), "".join(parts))


# ---------------------------------------------------------------- pizza e radial


def _point(radius: float, angle: float) -> tuple[float, float]:
    """Ponto no círculo: ângulo 0 é o topo, cresce no sentido horário."""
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
        raise ValueError(f"gráfico: {what} não aceita valores negativos")
    return pairs


def _pie(
    data: Mapping[str, Any] | Sequence[tuple[Any, Any]], *, label: str, donut: bool, center: Center, legend: bool
) -> str:
    pairs = _pairs(data, "fatia")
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
        parts.append(f'<path class="slice" d="{d}" fill="{_color(k)}" {_tip("", [(name, value, k)])}/>')
        angle = end
    body = "".join(parts) + (_center(center) if donut else "") + (_legend(names, _PIE, height) if names else "")
    share = "; ".join(f"{name} {_text(value)} ({_text(100 * value / total)}%)" for name, value in pairs[:8])
    return _svg(_PIE, height, f"{label}. {share}", body)


def _ring(index: int, radius: float, thick: float, fraction: float) -> str:
    """Trilho (`--muted`) e arco de progresso de um anel."""
    mid = _fmt(_PIE / 2)
    track = (
        f'<circle cx="{mid}" cy="{mid}" r="{_fmt(radius)}" fill="none" stroke="var(--muted)" '
        f'stroke-width="{_fmt(thick)}"/>'
    )
    if fraction <= 0:
        return track
    d = _slice(radius, 0, 0, min(2 * math.pi * fraction, 2 * math.pi - 1e-4)).split("L")[0]  # só o arco
    return track + (
        f'<path class="ring-arc" d="{d}" fill="none" stroke="{_color(index)}" stroke-width="{_fmt(thick)}" '
        'stroke-linecap="round"/>'
    )


def _radial(data: Mapping[str, Any] | float, *, maximum: float, label: str, center: Center, legend: bool) -> str:
    single = not isinstance(data, Mapping)
    pairs = [("", _number(data, what="valor"))] if single else _pairs(data, "anel")
    if not 0 < len(pairs) <= _COLORS:
        raise ValueError(f"RadialChart: de 1 a {_COLORS} anéis, veio {len(pairs)}")
    thick = 18.0 if len(pairs) == 1 else 14.0
    names = [name for name, _ in pairs] if legend and not single else []
    height = _PIE + _legend_h(names, _PIE)
    parts = []
    for k, (name, value) in enumerate(pairs):
        radius = _PIE / 2 - thick / 2 - 4 - k * (thick + 6)
        fraction = max(0.0, min(value / maximum, 1.0))
        track_and_arc = _ring(k, radius, thick, fraction)
        parts.append(f'<g class="ring" {_tip("", [(name, value, k)])}>{track_and_arc}</g>')
    if single and center is None:
        center = f"{_text(100 * pairs[0][1] / maximum)}%"
    body = "".join(parts) + _center(center) + (_legend(names, _PIE, height) if names else "")
    spoken = "; ".join(f"{name or 'valor'} {_text(value)} de {_text(maximum)}" for name, value in pairs)
    return _svg(_PIE, height, f"{label}. {spoken}", body)


# ---------------------------------------------------------------- componentes


class Sparkline(Node):
    """Linha compacta sem eixos: `Sparkline([3, 5, 4, 8])`."""

    kind = "chart"

    def __init__(self, values: Sequence[Any], *, label: str = "Sparkline", **props: Any) -> None:
        super().__init__(svg=_sparkline(values, label=label), chart="sparkline", **props)


class LineChart(Node):
    """Linhas, uma por série: `LineChart({"Receita": (10, 12, 9), "Custo": (5, 6, 7)}, labels=("Jan", "Fev", "Mar"))`.

    `legend=True` mostra a legenda; `smooth=True` suaviza as curvas; `aspect=4` deixa o gráfico mais baixo
    (largura:altura, padrão 2), para cartões de largura total.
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
        label: str = "Gráfico de linhas",
        **props: Any,
    ) -> None:
        svg = _line_area(
            series, labels, label=label, legend=legend, area=False, stacked=False, smooth=smooth, aspect=aspect
        )
        super().__init__(svg=svg, chart="line", **props)


class AreaChart(Node):
    """Áreas com gradiente, uma por série: `AreaChart({"Desktop": (186, 305)}, labels=("Jan", "Fev"))`.

    `stacked=True` empilha as séries (valores não negativos); `smooth=False` usa segmentos retos; `aspect=`
    como no `LineChart`.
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
        label: str = "Gráfico de área",
        **props: Any,
    ) -> None:
        svg = _line_area(
            series, labels, label=label, legend=legend, area=True, stacked=stacked, smooth=smooth, aspect=aspect
        )
        super().__init__(svg=svg, chart="area", **props)


class BarChart(Node):
    """Barras. Uma série: `BarChart([("Jan", 4), ("Fev", 7)])`. Várias: `BarChart({"A": (1, 2), "B": (3, 4)},
    labels=("Jan", "Fev"))`. `horizontal=True` deita as barras; `stacked=True` empilha as séries;
    `aspect=` como no `LineChart` (barras em pé)."""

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
        label: str = "Gráfico de barras",
        **props: Any,
    ) -> None:
        if not isinstance(data, Mapping):
            labels, data = [name for name, _ in data], {"": [value for _, value in data]}
        svg = _bars(data, labels, label=label, legend=legend, horizontal=horizontal, stacked=stacked, aspect=aspect)
        super().__init__(svg=svg, chart="bar", **props)


class PieChart(Node):
    """Pizza: `PieChart({"Chrome": 275, "Safari": 200})`. `donut=True` abre o miolo, onde `center`
    escreve um texto (`"1.125"` ou `("1.125", "Visitantes")`)."""

    kind = "chart"

    def __init__(
        self,
        data: Mapping[str, Any] | Sequence[tuple[Any, Any]],
        *,
        donut: bool = False,
        center: Center = None,
        legend: bool = False,
        label: str = "Gráfico de pizza",
        **props: Any,
    ) -> None:
        svg = _pie(data, label=label, donut=donut, center=center, legend=legend)
        super().__init__(svg=svg, chart="pie", **props)


class RadialChart(Node):
    """Progresso radial: `RadialChart(72)` (anel único, mostra "72%") ou `RadialChart({"A": 60, "B": 30})`
    (até 5 anéis concêntricos). `maximum` é o valor do anel cheio."""

    kind = "chart"

    def __init__(
        self,
        data: Mapping[str, Any] | float,
        *,
        maximum: float = 100,
        center: Center = None,
        legend: bool = False,
        label: str = "Gráfico radial",
        **props: Any,
    ) -> None:
        if not maximum > 0:
            raise ValueError(f"RadialChart: maximum precisa ser positivo, veio {maximum!r}")
        svg = _radial(data, maximum=float(maximum), label=label, center=center, legend=legend)
        super().__init__(svg=svg, chart="radial", **props)
