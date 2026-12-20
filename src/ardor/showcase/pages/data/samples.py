"""Sample data of the data pages."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from ...data.dice import Dice

CUSTOMERS = (
    "Ann Smith",
    "Ben Lee",
    "Cara Dunn",
    "Dan Reed",
    "Ella Price",
    "Finn Nolan",
    "Gia Hale",
    "Hugo Moss",
)


STATUS = ("Paid", "Pending", "Cancelled", "Refunded")


BOOT_LOG = (
    "10:02:11 INFO  server started on port 8000",
    "10:02:11 INFO  connected to database ardor_dev",
    "10:02:14 WARN  cache empty, warming up",
    "10:02:15 INFO  GET /orders 200 12ms",
    "10:02:19 ERROR POST /payments 502 card declined",
)


@dataclass(frozen=True, slots=True)
class Order:
    number: int
    customer: str
    status: str
    total: float
    day: date


def make_orders(count: int = 40) -> tuple[Order, ...]:
    rng = Dice(7)
    start = date(2026, 1, 1)
    return tuple(
        Order(
            1000 + n,
            rng.choice(CUSTOMERS),
            rng.choice(STATUS),
            round(rng.uniform(40, 2800), 2),
            start + timedelta(days=rng.randrange(300)),
        )
        for n in range(count)
    )


@dataclass(frozen=True, slots=True)
class Task:
    id: int
    title: str
    status: str | None = "To do"
    tags: tuple[str, ...] = ()
    owner: str | None = None
    due: date | None = None
    estimate: float | None = None
    done: bool = False
    link: str = ""


TASKS = (
    Task(1, "Design the login screen", "In progress", ("Design",), "Ann", date(2026, 12, 28), 5, False),
    Task(2, "Migrate the orders table", "To do", ("Backend", "Urgent"), "Ben", date(2026, 12, 22), 8.5),
    Task(3, "Fix the date filter", "Review", ("Bug",), "Cara", date(2026, 12, 21), 2, False),
    Task(
        4,
        "Write the getting started guide",
        "Done",
        ("Docs",),
        "Dan",
        date(2026, 12, 15),
        3,
        True,
        "https://example.com/guide",
    ),
)
