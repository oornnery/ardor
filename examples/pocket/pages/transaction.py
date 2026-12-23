"""One transaction: the amount, its details, the budget it belongs to and Delete."""

from __future__ import annotations

from ardor import Button, Card, Column, Empty, Icon, Row, Separator, Text, format_date

from ..components.budget_bar import budget_bar
from ..components.touch import TOUCH
from ..data import budgets
from ..state import Pocket


def transaction_page(s: Pocket):
    entry = next((t for t in s.transactions if t.id == s.opened), None)
    if entry is None:
        with Empty(icon="receipt-text", title="This transaction was deleted", key="gone"):
            yield Button("See all transactions", variant="outline", to="activity", height=TOUCH)
        return
    with Card(key="detail"):
        with Column(gap=1, align="center"):
            yield Icon(entry.kind.icon, size=24)
            yield Text(
                s.money(entry.amount, signed=True),
                size="3xl",
                weight="semibold",
                key="detail-amount",
            )
            yield Text(entry.title, muted=True)
        with Column(gap=3):
            for name, value in (
                ("Type", "Income" if entry.amount > 0 else "Expense"),
                ("Category", entry.kind.title),
                ("Date", format_date(entry.day, style="long")),
            ):
                yield Separator()
                yield Row(Text(name, muted=True), Text(value), justify="between")
    used = next((b for b in budgets(s.transactions, entry.day, s.budget) if b.category == entry.category), None)
    if used is not None:
        with Card(title=f"Budget in {format_date(entry.day, style='month_year')}", key="detail-budget"):
            yield budget_bar(s, used)
    yield Button(
        "Delete transaction",
        icon="trash-2",
        variant="outline",
        height=TOUCH,
        css={"color": "var(--destructive)"},
        on_click=Pocket.ask_delete,
        value=entry.id,
        key="delete",
    )
