"""Home: the balance, the month against the budget, the last days and the latest transactions."""

from __future__ import annotations

from calendar import monthrange
from decimal import Decimal

from ardor import BarChart, Button, Card, Column, Grid, Progress, Row, Text, format_date

from ..components.group import group
from ..components.touch import TOUCH
from ..components.transaction_row import transaction_row
from ..data import balance, daily_spending, in_month, spent
from ..state import Pocket

LATEST = 5


def balance_card(s: Pocket):
    month = in_month(s.transactions, s.today)
    out = spent(month)
    income = sum((t.amount for t in month if t.amount > 0), Decimal(0))
    left = s.budget - out
    days = monthrange(s.today.year, s.today.month)[1] - s.today.day + 1
    with Card(key="balance"):
        with Column(gap=1):
            yield Text("Balance", size="sm", muted=True)
            yield Text(
                s.money(balance(s.transactions)),
                size="3xl",
                weight="semibold",
                key="balance-value",
            )
            yield Text(
                f"{s.money(income)} received in {format_date(s.today, style='month_year')}", size="sm", muted=True
            )
        with Column(gap=2):
            with Row(justify="between"):
                yield Text("Spent this month", weight="medium")
                yield Text(f"{s.money(out)} of {s.money(s.budget)}", size="sm", muted=True, key="month-spent")
            yield Progress(float(min(out * 100 / s.budget, 100)), label="Monthly budget used")
            yield Text(
                f"{s.money(left / days)} a day for the next {days} days" if left > 0 else f"{s.money(-left)} over",
                size="sm",
                muted=True,
            )


def week_card(s: Pocket):
    days = daily_spending(s.transactions, s.today)
    total = sum(amount for _, amount in days)
    with Card(title="Last 7 days", description=f"{s.money(total)} spent", key="week"):
        yield BarChart(
            {"Spent": [float(amount) for _, amount in days]},
            labels=[f"{day:%a}" for day, _ in days],
            y_axis=False,
            label="Spending on each of the last 7 days",
            key="week-chart",
        )


def home_page(s: Pocket):
    with Grid(cols=2, narrow=1, gap=4):
        yield balance_card(s)
        yield week_card(s)
    yield group(
        "Latest transactions",
        [transaction_row(s, entry, dated=True) for entry in s.transactions[:LATEST]],
        end=Button("See all", variant="ghost", to="activity", height=TOUCH, key="see-all"),
        key="latest",
    )
