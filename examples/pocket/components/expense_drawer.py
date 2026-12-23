"""The "Add expense" drawer, opened by the Fab."""

from __future__ import annotations

from ardor import Button, Column, DatePicker, Drawer, Form, Input, Text

from ..data import CATEGORIES
from ..state import Pocket
from .touch import TOUCH, choices


def expense_drawer(s: Pocket):
    with (
        Drawer(open=s.adding, on_change=Pocket.set_adding, title="Add expense", size="lg", key="expense-drawer"),
        Form(on_submit=Pocket.save_expense, key="expense-form"),
        Column(gap=4),
    ):
        yield Input(
            s.amount,
            type="number",
            step="0.01",
            label=f"Amount ({s.currency})",
            placeholder="0.00",
            error=s.errors[0] or None,
            size="lg",
            key="expense-amount",
        )
        with Column(gap=2):
            yield Text("Category", weight="medium")
            yield choices(
                [(name, c.title, c.icon) for name, c in CATEGORIES.items()],
                s.new_category,
                Pocket.pick_new_category,
                key="expense-category",
            )
        yield Input(s.note, label="Note", placeholder="Where or what for", max_length=60, size="lg", key="expense-note")
        yield DatePicker(
            Pocket.day,
            max=s.today.isoformat(),
            today=s.today,
            label="Date",
            error=s.errors[1] or None,
            width="100%",
            key="expense-day",
        )
        yield Button("Save expense", submit=True, height=TOUCH, width="100%", key="save-expense")
