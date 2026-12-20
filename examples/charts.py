"""Charts-only dashboard, following the shadcn/ui charts: area, bar, line, pie, donut and radial.

    uv run python examples/charts.py [--web]
    uv run python examples/charts.py --screenshot charts.png --size 1100x900

Fixed data (no network), so the example runs anywhere.
"""

from ardor import App, Badge, Card, Column, Grid, Header, Heading, Row, Spacer, State, Text, ThemeToggle
from ardor.components.charts import AreaChart, BarChart, LineChart, PieChart, RadialChart, Sparkline

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun")
VISITORS = {
    "Desktop": (186, 305, 237, 273, 209, 314),
    "Mobile": (80, 200, 120, 190, 130, 140),
}
REVENUE = {"Revenue": (4200, 5100, 4800, 6200, 5900, 7300), "Cost": (3100, 3300, 3600, 3900, 4100, 4300)}
BROWSERS = {"Chrome": 275, "Safari": 200, "Firefox": 187, "Edge": 173, "Other": 90}
TEAMS = {"Platform": 42, "Product": 31, "Data": 24, "Support": 17}
SQUADS = {"Shipped": (12, 15, 11, 18, 16, 21), "In progress": (6, 4, 7, 5, 8, 6)}


class Panel(State):
    pass


def view(s: Panel):
    with Header("Charts"):
        yield Spacer()
        yield ThemeToggle()
    with Column(gap=6, pad=6, grow=True, css={"overflow_y": "auto"}):
        yield Heading("Dashboard", level=2)
        with Grid(cols=2, gap=6):
            with Card(title="Visitors", description="January to June", key="area"):
                yield AreaChart(VISITORS, MONTHS, stacked=True, legend=True, label="Visitors per month")
            with Card(title="Revenue and cost", description="In thousands", key="line"):
                yield LineChart(REVENUE, MONTHS, legend=True, smooth=True, label="Revenue and cost per month")
            with Card(title="Tasks per month", description="Shipped and in progress", key="bars"):
                yield BarChart(SQUADS, MONTHS, legend=True, label="Tasks per month")
            with Card(title="Browsers", description="Share of traffic", key="bars-h"):
                yield BarChart(list(BROWSERS.items()), horizontal=True, label="Visits per browser")
        with Grid(cols=3, gap=6):
            with Card(title="Browsers", description="Last month", key="pie"):
                yield PieChart(BROWSERS, legend=True, label="Browsers")
            with Card(title="Teams", description="People per area", key="donut"):
                yield PieChart(TEAMS, donut=True, center=(str(sum(TEAMS.values())), "people"), legend=True)
            with Card(title="Quarter goal", description="72% complete", key="radial"):
                yield RadialChart(72, label="Quarter goal")
        with Grid(cols=2, gap=6, css={"align_items": "start"}):
            with Card(title="Goals by area", description="Percentage of each goal", key="rings"):
                yield RadialChart({"Sales": 82, "Support": 64, "Product": 45}, legend=True)
            with Card(title="Summary", key="summary"):
                for name, tone, status in (
                    ("Latency (24h)", "success", "stable"),
                    ("Errors (24h)", "warning", "watch"),
                ):
                    with Row(gap=3, align="center", justify="between"):
                        yield Text(name, muted=True)
                        yield Badge(status, tone=tone)
                yield Sparkline([42, 40, 44, 41, 39, 45, 43, 40], label="Latency over the last 24 hours")


if __name__ == "__main__":
    App(Panel(), view, title="Charts", theme="light").run()
