"""A transaction in a list: icon, name, where it belongs and the amount. A tap opens it."""

from __future__ import annotations

from datetime import date, timedelta

from ardor import Item, Text, format_date

from ..data import Transaction
from ..state import Pocket


def day_name(day: date, today: date) -> str:
    if day == today:
        return "Today"
    if day == today - timedelta(days=1):
        return "Yesterday"
    return format_date(day, style="day_month" if day.year == today.year else "medium")


def transaction_row(s: Pocket, entry: Transaction, *, dated: bool = False):
    kind = entry.kind.title if entry.note else ""  # without a note, the title already is the category
    where = " · ".join(part for part in (kind, day_name(entry.day, s.today) if dated else "") if part)
    yield Item(
        title=entry.title,
        description=where or None,
        icon=entry.kind.icon,
        actions=Text(s.money(entry.amount, signed=True), weight="medium", css={"font-variant-numeric": "tabular-nums"}),
        size="sm",
        on_click=Pocket.open_transaction,
        value=entry.id,
        key=f"entry-{entry.id}",
    )
