"""Gráficos em SVG gerado no Python, no padrão dos charts do shadcn/ui (sem biblioteca JS).

Só números viram coordenadas; rótulos e nomes passam por `html.escape` antes de entrar no markup.
As séries usam `var(--chart-1..5)`. O SVG vai pronto para um nó folha; o tooltip é o único JS e lê o
atributo `data-tip` de cada coluna/fatia (`[título, [[nome, valor, cor 1..5], ...]]`).
"""

from __future__ import annotations

import html
import json
import math
from collections.abc import Mapping, Sequence
from typing import Any, NamedTuple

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
    parts = [f"{name or 'values'}: from {_text(min(v))} to {_text(max(v))}" for name, v in series[:5] if v]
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
