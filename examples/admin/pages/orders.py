"""Orders: a table with filter, sorting, paging and row actions."""

from __future__ import annotations

from ardor import DataTable, MenuItem, MenuSeparator, TableColumn

from ..data import STATUS
from ..state import Admin

COLUMNS = (
    TableColumn("number", "Order", width="6rem", sortable=True, format=lambda n: f"#{n}"),
    TableColumn("customer", "Customer", sortable=True, searchable=True),
    TableColumn("status", "Status", width="9rem", sortable=True, badge=STATUS),
    TableColumn("method", "Payment", width="8rem", sortable=True),
    TableColumn("total", "Total", width="9rem", sortable=True, format="money"),
    TableColumn("day", "Date", width="8rem", sortable=True, format="date"),
)
ORDER_ACTIONS = (
    MenuItem("View details", Admin.show_order, icon="eye"),
    MenuItem("Copy number", Admin.copy_number, icon="copy"),
    MenuSeparator(),
    MenuItem("Cancel order", Admin.ask_cancel, icon="ban", destructive=True),
)


def orders_page(s: Admin):
    yield DataTable(
        s.orders,
        COLUMNS,
        state=Admin.table,
        page_size=8,
        actions=ORDER_ACTIONS,
        on_pick=Admin.show_order,
        placeholder="Filter by customer...",
        key="orders",
    )
