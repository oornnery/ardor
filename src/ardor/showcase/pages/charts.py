"""Gráficos: Sparkline, LineChart, AreaChart, BarChart, PieChart e RadialChart."""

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

MONTHS = ("Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez")
SALES = {
    "Receita": (18, 22, 19, 27, 31, 29, 35, 38, 36, 42, 47, 52),
    "Custo": (12, 13, 12, 15, 17, 16, 18, 19, 19, 21, 22, 24),
}
VISITORS = {
    "Desktop": (186, 305, 237, 273, 209, 314),
    "Celular": (80, 200, 120, 190, 130, 140),
    "Tablet": (34, 52, 41, 48, 39, 60),
}
HALF_YEAR = MONTHS[:6]
PERIODS = [("3m", "3 meses"), ("6m", "6 meses")]
BROWSERS = {"Chrome": 275, "Safari": 200, "Firefox": 187, "Edge": 173, "Outros": 90}
PAYMENTS = {"Pix": 540, "Cartão": 320, "Boleto": 140}
TEAM = {"Produto": 12, "Engenharia": 28, "Suporte": 9, "Vendas": 14}
RINGS = {"Vendas": 82, "Suporte": 64, "Produto": 45}
SEATS = (
    ("Norte", 420),
    ("Sul", 380),
    ("Leste", 295),
    ("Oeste", 240),
    ("Centro", 180),
)
REGIONS = {"Planejado": (400, 350, 300, 250), "Realizado": (420, 380, 295, 240)}
QUARTERS = ("Norte", "Sul", "Leste", "Oeste")
WIDE = 36  # rem: a largura em que um gráfico fica confortável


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
    yield ToggleGroup(ChartsState.metric, [("orders", "Pedidos"), ("visits", "Visitas")], required=True)
    yield Column(Sparkline(values, label="Últimos 8 dias"), width=32)
    yield Text(f"Último valor: {values[-1]}", muted=True, size="sm")


def spark_rows(s):
    rows = (
        ("Pedidos", [4, 7, 5, 9, 8, 12, 11, 15], "152"),
        ("Visitas", [30, 26, 31, 24, 22, 20, 18, 17], "1.204"),
        ("Conversão", [3, 3, 4, 4, 3, 5, 5, 6], "3,8%"),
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
        "Linha compacta, sem eixos nem legenda: cabe numa célula de tabela ou ao lado de um número.",
        demo(spark_basic, "Padrão", "Ocupa a largura do contêiner; o `Column(width=...)` a limita."),
        demo(spark_rows, "Em linhas de resumo", "Cada linha tem a própria escala.", width=24),
        props={
            "values": "A lista de números, na ordem do tempo.",
            "label": "Descrição para leitores de tela.",
        },
    )


# ---------------------------------------------------------------- LineChart


def line_basic(s):
    yield LineChart(SALES, MONTHS, legend=True, smooth=s.charts.smooth, label="Receita e custo em 2026")
    yield Switch(ChartsState.smooth, "Curvas suaves")


def line_wide(s):
    yield LineChart({"Receita": SALES["Receita"]}, MONTHS, aspect=4, label="Receita mensal")


def line_single(s):
    yield LineChart({"Visitas": (320, 410, 380, 520, 480, 610)}, HALF_YEAR, smooth=True, label="Visitas")


@docs("charts", "LineChart")
def line_chart(s):
    yield page(
        "LineChart",
        "Uma linha por série, com tooltip ao passar o mouse e cores do tema (`--chart-1` a `--chart-5`).",
        demo(
            line_basic,
            "Padrão",
            "O mapa vai de nome da série à lista de valores; `labels` nomeia o eixo X.",
            width=WIDE,
        ),
        demo(line_wide, "Mais baixo", "`aspect=4` (largura:altura) serve a um cartão de largura total.", width=WIDE),
        demo(line_single, "Uma série suave", width=WIDE),
        props={
            "series": "Mapa de nome da série para a lista de valores.",
            "labels": "Os rótulos do eixo X, um por ponto.",
            "legend": "Mostra a legenda embaixo.",
            "smooth": "Curvas suaves, sem passar dos valores.",
            "aspect": "Proporção largura:altura. Maior, mais baixo.",
            "label": "Descrição para leitores de tela.",
        },
    )


# ---------------------------------------------------------------- AreaChart


def area_basic(s):
    months = HALF_YEAR if s.charts.period == "6m" else HALF_YEAR[3:]
    cut = len(HALF_YEAR) - len(months)
    series = {name: values[cut:] for name, values in VISITORS.items() if name != "Tablet"}
    yield ToggleGroup(ChartsState.period, PERIODS, label="Período")
    yield AreaChart(series, months, legend=True, label="Visitantes")


def area_stacked(s):
    yield AreaChart(VISITORS, HALF_YEAR, stacked=s.charts.stacked, legend=True, label="Visitantes por dispositivo")
    yield Switch(ChartsState.stacked, "Empilhar")


def area_straight(s):
    yield AreaChart({"Pedidos": (12, 18, 15, 24, 21, 30)}, HALF_YEAR, smooth=False, aspect=3, label="Pedidos")


@docs("charts", "AreaChart")
def area_chart(s):
    yield page(
        "AreaChart",
        "Áreas com gradiente, uma por série. Empilhar mostra a soma e a parte de cada uma.",
        demo(area_basic, "Padrão", "O botão muda os dados; o gráfico é refeito no Python.", width=WIDE),
        demo(
            area_stacked,
            "Empilhado",
            "`stacked=True` soma por cima da série anterior (só valores não negativos).",
            width=WIDE,
        ),
        demo(area_straight, "Retas e mais baixo", "`smooth=False` usa segmentos retos; `aspect=3` achata.", width=WIDE),
        props={
            "series": "Mapa de nome da série para a lista de valores.",
            "labels": "Os rótulos do eixo X.",
            "stacked": "Empilha as séries.",
            "smooth": "Curvas suaves (padrão) ou segmentos retos.",
            "legend": "Mostra a legenda.",
            "aspect": "Proporção largura:altura.",
            "label": "Descrição para leitores de tela.",
        },
    )


# ---------------------------------------------------------------- BarChart


def bar_basic(s):
    seats = SEATS[:3] if s.charts.ranking == "top" else SEATS
    yield ToggleGroup(ChartsState.ranking, [("all", "Todas"), ("top", "Três maiores")], required=True)
    yield BarChart(seats, aspect=2.5, label="Vendas por região")


def bar_groups(s):
    yield BarChart(
        REGIONS,
        QUARTERS,
        stacked=s.charts.stacked,
        horizontal=s.charts.horizontal,
        legend=True,
        label="Meta e resultado por região",
    )
    with Row(gap=5):
        yield Switch(ChartsState.stacked, "Empilhar")
        yield Switch(ChartsState.horizontal, "Deitar")


def bar_horizontal(s):
    yield BarChart(SEATS, horizontal=True, label="Vendas por região, em barras deitadas")


@docs("charts", "BarChart")
def bar_chart(s):
    yield page(
        "BarChart",
        "Barras verticais ou horizontais, de uma série (lista de pares) ou de várias (lado a lado ou empilhadas).",
        demo(bar_basic, "Uma série", "Uma lista de `(rótulo, valor)` basta.", width=WIDE),
        demo(bar_groups, "Várias séries", "`stacked` e `horizontal` combinam entre si.", width=WIDE),
        demo(bar_horizontal, "Horizontal", "Bom para rótulos longos e rankings.", width=WIDE),
        props={
            "data": "Lista de `(rótulo, valor)` ou mapa de série para valores.",
            "labels": "Os rótulos das categorias (com várias séries).",
            "horizontal": "Deita as barras.",
            "stacked": "Empilha as séries.",
            "legend": "Mostra a legenda.",
            "aspect": "Proporção largura:altura (barras em pé).",
            "label": "Descrição para leitores de tela.",
        },
    )


# ---------------------------------------------------------------- PieChart


def pie_basic(s):
    data = BROWSERS if s.charts.dataset == "browsers" else PAYMENTS
    yield ToggleGroup(ChartsState.dataset, [("browsers", "Navegadores"), ("payments", "Pagamentos")], required=True)
    yield PieChart(data, legend=True, label="Participação por categoria")


def pie_donut(s):
    total = sum(PAYMENTS.values())
    center = (f"{total:,}".replace(",", "."), "pagamentos") if s.charts.donut else None
    yield PieChart(PAYMENTS, donut=s.charts.donut, center=center, legend=True, label="Formas de pagamento")
    yield Switch(ChartsState.donut, "Rosca")


def pie_team(s):
    yield PieChart(TEAM, donut=True, center=(str(sum(TEAM.values())), "pessoas"), label="Equipe por área")


@docs("charts", "PieChart")
def pie_chart(s):
    yield page(
        "PieChart",
        "Pizza (ou rosca) com fatias proporcionais e tooltip. Passe o mouse numa fatia para ver o valor.",
        demo(pie_basic, "Padrão", "Um mapa de nome para valor.", width=22),
        demo(pie_donut, "Rosca com total", "`donut=True` abre o miolo; `center` escreve nele.", width=22),
        demo(pie_team, "Rosca sem legenda", width=22),
        props={
            "data": "Mapa de nome para valor, ou lista de `(nome, valor)`.",
            "donut": "Abre o miolo.",
            "center": 'Texto do miolo: `"1.125"` ou `("1.125", "Visitantes")`.',
            "legend": "Mostra a legenda.",
            "label": "Descrição para leitores de tela.",
        },
    )


# ---------------------------------------------------------------- RadialChart


def radial_basic(s):
    yield RadialChart(s.charts.goal, label="Meta do trimestre")
    yield Slider(ChartsState.goal, min=0, max=100, label="Progresso da meta")


def radial_rings(s):
    yield RadialChart(RINGS, legend=True, label="Metas por área")


def radial_max(s):
    yield RadialChart({"Arrecadado": 8400}, maximum=12000, center=("R$ 8,4 mil", "de R$ 12 mil"), label="Arrecadação")


@docs("charts", "RadialChart")
def radial_chart(s):
    yield page(
        "RadialChart",
        "Progresso em anel: um valor, ou até cinco anéis concêntricos.",
        demo(radial_basic, "Padrão", "Um número vira um anel com a porcentagem no meio.", width=18),
        demo(radial_rings, "Vários anéis", "Um mapa de nome para valor, um anel por item.", width=18),
        demo(radial_max, "Outra escala e texto central", "`maximum` é o valor do anel cheio.", width=18),
        props={
            "data": "Um número, ou mapa de nome para valor (até cinco).",
            "maximum": "O valor do anel cheio.",
            "center": "Texto do miolo.",
            "legend": "Mostra a legenda.",
            "label": "Descrição para leitores de tela.",
        },
    )
