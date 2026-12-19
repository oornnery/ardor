"""Pedidos: o DataTable do shadcn/ui com 5 mil linhas (filtro, colunas, ordenação, seleção e página).

    uv run python examples/datatable.py [--web]

Os pedidos são gerados com semente fixa (sem rede nem arquivo).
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
    "Pago": "success",
    "Pendente": "warning",
    "Cancelado": "destructive",
    "Reembolsado": "secondary",
}
NAMES = ("Ana", "Bruno", "Carla", "Diego", "Elisa", "Fábio", "Gabi", "Hugo", "Irene", "João")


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
    TableColumn("number", "Pedido", width="6rem", sortable=True),
    TableColumn("customer", "Cliente", sortable=True, searchable=True),
    TableColumn("status", "Status", width="9rem", sortable=True, badge=STATUS),
    TableColumn("total", "Total", width="9rem", sortable=True, format="money"),
    TableColumn("day", "Data", width="8rem", sortable=True, format="date"),
)


class Orders(State):
    rows: tuple[Order, ...] = field(default_factory=make_orders)
    table: TableState = TableState()
    dark: bool = False

    def copy_number(self, row: Order) -> None:
        toast(f"Pedido {row.number} copiado")


def view(s: Orders):
    with Page(gap=4):
        with Header("Pedidos"):
            yield ThemeToggle(Orders.dark)
        yield DataTable(
            s.rows,
            COLUMNS,
            state=Orders.table,
            page_size=10,
            actions=[MenuItem("Copiar número", Orders.copy_number)],
            key="orders",
        )


if __name__ == "__main__":
    App(Orders(), view, title="Pedidos").run()
