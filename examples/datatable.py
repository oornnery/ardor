"""Orders: the shadcn/ui DataTable with 5,000 rows (filter, columns, sorting, selection and paging).

    uv run python examples/datatable.py [--web]

The orders are generated with a fixed seed (no network or file).
"""

import random
from dataclasses import dataclass, field
from datetime import date, timedelta

from ardor import (
    App,
    DataTable,
    Header,
    MenuItem,
    Page,
    State,
    TableColumn,
    TableState,
    ThemeToggle,
    toast,
)
from ardor.components.content import Tone

STATUS: dict[str, Tone] = {
    "Paid": "success",
    "Pending": "warning",
    "Cancelled": "destructive",
    "Refunded": "secondary",
}
NAMES = ("Ana", "Bruno", "Carla", "Diego", "Elisa", "Fabio", "Gabi", "Hugo", "Irene", "John")


@dataclass(frozen=True, slots=True)
class Order:
    number: int
    customer: str
    status: str
    total: float
    day: date


def make_orders(count: int = 5000) -> tuple[Order, ...]:
    rng = random.Random(7)
    start = date(2026, 1, 1)
    return tuple(
        Order(
            1000 + n,
            f"{rng.choice(NAMES)} {rng.choice(NAMES)}",
            rng.choice(tuple(STATUS)),
            round(rng.uniform(20, 3000), 2),
            start + timedelta(days=rng.randrange(360)),
        )
        for n in range(count)
    )


COLUMNS = (
    TableColumn("number", "Order", width="6rem", sortable=True),
    TableColumn("customer", "Customer", sortable=True, searchable=True),
    TableColumn("status", "Status", width="9rem", sortable=True, badge=STATUS),
    TableColumn("total", "Total", width="9rem", sortable=True, format="money"),
    TableColumn("day", "Date", width="8rem", sortable=True, format="date"),
)


class Orders(State):
    rows: tuple[Order, ...] = field(default_factory=make_orders)
    table: TableState = TableState()
    dark: bool = False

    def copy_number(self, row: Order) -> None:
        toast(f"Order {row.number} copied")


def view(s: Orders):
    with Page(gap=4):
        with Header("Orders"):
            yield ThemeToggle(Orders.dark)
        yield DataTable(
            s.rows,
            COLUMNS,
            state=Orders.table,
            page_size=10,
            actions=[MenuItem("Copy number", Orders.copy_number)],
            key="orders",
        )


if __name__ == "__main__":
    App(Orders(), view, title="Orders").run()
