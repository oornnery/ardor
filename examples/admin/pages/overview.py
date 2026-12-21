"""Overview: the four numbers, revenue by channel, recent activity and the breakdowns."""

from __future__ import annotations

from ardor import (
    AreaChart,
    Badge,
    BarChart,
    Card,
    CardAction,
    Grid,
    ItemGroup,
    PieChart,
    Row,
    Stat,
    Text,
    ToggleGroup,
)
from ardor.components.content import Tone

from ..components.person_item import person_item
from ..data import CATEGORIES, METHODS, metrics, money, percent, revenue_series, share
from ..state import Admin


def metric_card(label: str, value: str, change: float, good_when_up: bool, hint: str):
    tone: Tone = "success" if (change >= 0) == good_when_up else "destructive"
    with Card(key=f"metric-{label}"):
        with Row(justify="between", align="center"):
            yield Text(label, muted=True, size="sm")
            yield Badge(percent(change), tone="outline", dot=tone)
        yield Stat("", value, delta=hint)


def revenue_card(s: Admin):
    series, labels = revenue_series(s.orders, s.period)
    with Card(title="Revenue by channel", description="Paid orders, in dollars", key="revenue"):
        yield CardAction(
            ToggleGroup(Admin.period, [("7d", "7 days"), ("30d", "30 days"), ("90d", "90 days")], key="period")
        )
        yield AreaChart(
            series, labels, stacked=True, legend=True, aspect=2.5, label="Revenue by channel", key="revenue-chart"
        )


def breakdown_row(s: Admin):
    with Grid(cols=2, gap=4):
        with Card(title="Revenue by category", description="Paid orders, in dollars", key="categories"):
            yield BarChart(share(s.orders, "category", CATEGORIES), label="Revenue by category")
        with Card(title="Payment method", description="Share of revenue", key="methods"):
            data = share(s.orders, "method", METHODS)
            center = (f"{sum(v for _, v in data) / 1000:,.0f}k", "$ paid")
            yield PieChart(data, donut=True, center=center, legend=True, label="Revenue by payment method")


def activity_card(s: Admin):
    with Card(title="Recent activity", description="The latest orders that came in", key="activity"), ItemGroup():
        for order in reversed(s.orders[-5:]):
            yield person_item(
                order.customer,
                f"#{order.number} · {order.status}",
                size="sm",
                actions=[Text(money(order.total), size="sm", weight="medium")],
                on_click=Admin.show_order,
                value=order,
                key=f"activity-{order.number}",
            )


def overview(s: Admin):
    with Grid(cols=4, gap=4):
        for card in metrics(s.orders):
            yield metric_card(*card)
    with Grid(cols="2fr 1fr", gap=4):
        yield revenue_card(s)
        yield activity_card(s)
    yield breakdown_row(s)
