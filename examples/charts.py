"""Painel só de gráficos, no padrão dos charts do shadcn/ui: área, barra, linha, pizza, donut e radial.

    uv run python examples/charts.py [--web]
    uv run python examples/charts.py --screenshot charts.png --size 1100x900

Dados fixos (sem rede), para o exemplo rodar em qualquer lugar.
"""

from ardor import App, Badge, Card, Column, Grid, Header, Heading, Row, Spacer, State, Text, ThemeToggle
from ardor.components.charts import AreaChart, BarChart, LineChart, PieChart, RadialChart, Sparkline

MONTHS = ("Jan", "Fev", "Mar", "Abr", "Mai", "Jun")
VISITORS = {
    "Desktop": (186, 305, 237, 273, 209, 314),
    "Mobile": (80, 200, 120, 190, 130, 140),
}
REVENUE = {"Receita": (4200, 5100, 4800, 6200, 5900, 7300), "Custo": (3100, 3300, 3600, 3900, 4100, 4300)}
BROWSERS = {"Chrome": 275, "Safari": 200, "Firefox": 187, "Edge": 173, "Outros": 90}
TEAMS = {"Plataforma": 42, "Produto": 31, "Dados": 24, "Suporte": 17}
SQUADS = {"Entregues": (12, 15, 11, 18, 16, 21), "Em andamento": (6, 4, 7, 5, 8, 6)}


class Panel(State):
    pass


def view(s: Panel):
    with Header("Gráficos"):
        yield Spacer()
        yield ThemeToggle()
    with Column(gap=6, pad=6, grow=True, css={"overflow_y": "auto"}):
        yield Heading("Painel", level=2)
        with Grid(cols=2, gap=6):
            with Card(title="Visitantes", description="Janeiro a junho", key="area"):
                yield AreaChart(VISITORS, MONTHS, stacked=True, legend=True, label="Visitantes por mês")
            with Card(title="Receita e custo", description="Em milhares de reais", key="line"):
                yield LineChart(REVENUE, MONTHS, legend=True, smooth=True, label="Receita e custo por mês")
            with Card(title="Tarefas por mês", description="Entregues e em andamento", key="bars"):
                yield BarChart(SQUADS, MONTHS, legend=True, label="Tarefas por mês")
            with Card(title="Navegadores", description="Participação no tráfego", key="bars-h"):
                yield BarChart(list(BROWSERS.items()), horizontal=True, label="Visitas por navegador")
        with Grid(cols=3, gap=6):
            with Card(title="Navegadores", description="Último mês", key="pie"):
                yield PieChart(BROWSERS, legend=True, label="Navegadores")
            with Card(title="Equipes", description="Pessoas por área", key="donut"):
                yield PieChart(TEAMS, donut=True, center=(str(sum(TEAMS.values())), "pessoas"), legend=True)
            with Card(title="Meta do trimestre", description="72% concluído", key="radial"):
                yield RadialChart(72, label="Meta do trimestre")
        with Grid(cols=2, gap=6, css={"align_items": "start"}):
            with Card(title="Metas por área", description="Percentual de cada meta", key="rings"):
                yield RadialChart({"Vendas": 82, "Suporte": 64, "Produto": 45}, legend=True)
            with Card(title="Resumo", key="summary"):
                for name, tone, status in (
                    ("Latência (24h)", "success", "estável"),
                    ("Erros (24h)", "warning", "atenção"),
                ):
                    with Row(gap=3, align="center", justify="between"):
                        yield Text(name, muted=True)
                        yield Badge(status, tone=tone)
                yield Sparkline([42, 40, 44, 41, 39, 45, 43, 40], label="Latência nas últimas 24 horas")


if __name__ == "__main__":
    App(Panel(), view, title="Gráficos", theme="light").run()
