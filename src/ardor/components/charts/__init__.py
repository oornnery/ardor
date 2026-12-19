"""Gráficos em SVG gerado no Python, no padrão dos charts do shadcn/ui (sem biblioteca JS).

Só números viram coordenadas; rótulos e nomes passam por `html.escape` antes de entrar no markup.
As séries usam `var(--chart-1..5)`. O SVG vai pronto para um nó folha; o tooltip é o único JS e lê o
atributo `data-tip` de cada coluna/fatia (`[título, [[nome, valor, cor 1..5], ...]]`).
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
