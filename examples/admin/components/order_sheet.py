"""The side panel with one order: opened from the orders table and from the activity feed."""

from __future__ import annotations

from ardor import Badge, Button, Row, Separator, Sheet, Text

from ..data import FIRST_ORDER, STATUS, money
from ..state import Admin


def order_sheet(s: Admin):
    order = s.orders[s.detail - FIRST_ORDER] if s.detail else None
    with Sheet(
        open=order is not None,
        on_change=Admin.set_detail_open,
        title=f"Order #{order.number}" if order else "Order",
        description=order.customer if order else None,
        key="order-sheet",
    ):
        if order is None:
            return
        yield Badge(order.status, tone=STATUS[order.status], dot=True)
        for label, value in (
            ("Total", money(order.total)),
            ("Payment", order.method),
            ("Category", order.category),
            ("Channel", order.channel),
            ("Date", order.day.strftime("%m/%d/%Y")),
        ):
            with Row(justify="between", key=f"detail-{label}"):
                yield Text(label, muted=True, size="sm")
                yield Text(value, size="sm", weight="medium")
        yield Separator()
        with Row(justify="end", gap=2):
            yield Button("Copy number", icon="copy", variant="outline", on_click=Admin.copy_number, value=order)
            yield Button(
                "Cancel order",
                icon="ban",
                variant="destructive",
                on_click=Admin.ask_cancel,
                value=order,
                disabled=order.status == "Cancelled",
            )
