"""The app state: every field the pages read and every handler they call."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from functools import partial
from typing import Literal

from ardor import Field, State, confirm, format_money, navigate, set_theme, toast

from .data import Transaction, budgets, parse_amount

BUDGET_STEP = 100
BUDGET_MIN = 500
BUDGET_MAX = 20_000
ALERT_PERCENT = 90


class Pocket(State):
    today: date
    transactions: tuple[Transaction, ...] = ()  # newest first
    opened: int | None = None  # the transaction on the detail page
    # activity
    query: Field = Field()
    category: str | None = None
    # new expense
    adding: bool = False
    amount: Field = Field()
    new_category: str = "groceries"
    note: Field = Field()
    day: str = ""
    errors: tuple[str, str] = ("", "")  # amount, date
    # settings
    theme: Literal["light", "dark", "system"] = "system"
    currency: str = "USD"
    budget: int = 2400
    alerts: bool = True

    def money(self, value: Decimal | int, *, signed: bool = False) -> str:
        text = format_money(value, currency=self.currency)
        return f"+{text}" if signed and value > 0 else text

    def set_adding(self, opened: bool) -> None:
        self.adding, self.errors = opened, ("", "")
        self.amount, self.note, self.day = Field(), Field(), self.today.isoformat()

    def pick_new_category(self, name: str) -> None:
        self.new_category = name

    def save_expense(self) -> None:
        amount = parse_amount(self.amount.value)
        self.errors = ("" if amount else "Enter an amount above zero.", "" if self.day else "Pick a date.")
        if amount is None or not self.day:
            return
        entry = Transaction(
            max((t.id for t in self.transactions), default=0) + 1,
            date.fromisoformat(self.day),
            self.new_category,
            self.note.value.strip(),
            -amount,
        )
        self.transactions = tuple(sorted((entry, *self.transactions), key=lambda t: t.day, reverse=True))
        self.set_adding(False)
        toast(
            f"{self.money(amount)} added to {entry.kind.title}",
            tone="success",
            description=self.budget_alert(entry),
            action=("Undo", partial(Pocket.remove, entry_id=entry.id)),
        )

    def budget_alert(self, entry: Transaction) -> str | None:
        """The line under the toast when the expense leaves its category close to the limit, or over it."""
        used = next(b for b in budgets(self.transactions, self.today, self.budget) if b.category == entry.category)
        this_month = (entry.day.year, entry.day.month) == (self.today.year, self.today.month)
        if not self.alerts or not this_month or used.percent < ALERT_PERCENT:
            return None
        return f"{used.percent}% of its budget is used."

    def remove(self, *, entry_id: int) -> None:
        self.transactions = tuple(t for t in self.transactions if t.id != entry_id)

    def open_transaction(self, entry_id: int) -> None:
        self.opened = entry_id
        navigate("transaction")

    def ask_delete(self, entry_id: int) -> None:
        confirm(
            "It will be removed from your balance and budgets. This cannot be undone.",
            Pocket.delete,
            value=entry_id,
            title="Delete this transaction?",
            yes="Delete",
            destructive=True,
        )

    def delete(self, entry_id: int) -> None:
        self.remove(entry_id=entry_id)
        navigate("activity")
        toast("Transaction deleted")

    def pick_category(self, name: str | None) -> None:
        self.category = name

    def show_category(self, name: str) -> None:
        self.query, self.category = Field(), name
        navigate("activity")

    def clear_filters(self) -> None:
        self.query, self.category = Field(), None

    def pick_theme(self, mode: Literal["light", "dark", "system"]) -> None:
        self.theme = mode
        set_theme(mode)

    def pick_currency(self, code: str) -> None:
        self.currency = code

    def change_budget(self, step: int) -> None:
        self.budget = min(BUDGET_MAX, max(BUDGET_MIN, self.budget + step))
