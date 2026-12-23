"""Budgets: how much of each category is used. A tap shows its transactions."""

from __future__ import annotations

from ardor import Column, Item, Progress, Row, Text, format_date

from ..components.budget_bar import budget_bar
from ..components.group import group
from ..data import Budget, budgets, in_month, spent
from ..state import Pocket


def category_row(s: Pocket, budget: Budget):
    with Item(on_click=Pocket.show_category, value=budget.category, key=f"budget-{budget.category}"):
        yield budget_bar(s, budget)


def budgets_page(s: Pocket):
    out = spent(in_month(s.transactions, s.today))
    with Column(gap=2, key="total"):
        yield Text(format_date(s.today, style="month_year"), size="sm", muted=True)
        with Row(justify="between", align="baseline"):
            yield Text(f"{s.money(out)} spent", size="lg", weight="semibold")
            yield Text(f"of {s.money(s.budget)}", size="sm", muted=True)
        yield Progress(float(min(out * 100 / s.budget, 100)), label="Monthly budget used")
    yield group(
        "Categories",
        [category_row(s, b) for b in budgets(s.transactions, s.today, s.budget)],
        key="categories",
    )
