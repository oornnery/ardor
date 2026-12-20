"""Sample data and pure helpers for the Aurora admin: no UI, no state. Seeded, so it runs the same everywhere."""

from __future__ import annotations

import random
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from functools import cache

from ardor.components.content import Tone

TODAY = date(2026, 12, 19)
SEED = 20261219
ORDER_COUNT = 2000
FIRST_ORDER = 1000
PERIODS = {"7d": 7, "30d": 30, "90d": 90}
STATUS: dict[str, Tone] = {
    "Paid": "success",
    "Pending": "warning",
    "Cancelled": "destructive",
    "Refunded": "secondary",
}
STATUS_WEIGHTS = (66, 18, 9, 7)
METHODS = ("Card", "Transfer", "PayPal")
CHANNELS = ("Online store", "App")
CATEGORIES = ("Fashion", "Home", "Electronics", "Beauty", "Sports")
FIRST_NAMES = ("Ana", "Ben", "Carla", "Dan", "Elena", "Frank", "Grace", "Henry", "Isabel", "John")
LAST_NAMES = ("Adams", "Baker", "Clark", "Davis", "Evans", "Foster", "Green", "Hall", "King", "Moore")
CITIES = ("New York", "Los Angeles", "Chicago", "Austin", "Seattle", "Boston", "Denver")
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
USER = ("Marina Costa", "Administrator")


@dataclass(frozen=True, slots=True)
class Customer:
    name: str
    email: str
    city: str


@dataclass(frozen=True, slots=True)
class Order:
    number: int
    customer: str
    status: str
    method: str
    channel: str
    category: str
    total: float
    day: date


def money(value: float, cents: bool = True) -> str:
    return f"${value:,.2f}" if cents else f"${value:,.0f}"


def percent(value: float, signed: bool = True) -> str:
    return f"{value:+.1f}%" if signed else f"{value:.1f}%"


def _ascii(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


@cache
def make_customers(count: int = 18) -> tuple[Customer, ...]:
    rng = random.Random(SEED)
    names: set[str] = set()
    while len(names) < count:
        names.add(f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}")
    return tuple(
        Customer(name, f"{_ascii(name).replace(' ', '.')}@example.com", rng.choice(CITIES)) for name in sorted(names)
    )


@cache
def make_orders() -> tuple[Order, ...]:
    rng = random.Random(SEED + 1)
    names = [c.name for c in make_customers()]
    days = sorted(int(90 * (1 - rng.random() ** 1.3)) for _ in range(ORDER_COUNT))  # more orders on recent days
    return tuple(
        Order(
            FIRST_ORDER + n,
            rng.choice(names),
            rng.choices(tuple(STATUS), STATUS_WEIGHTS)[0],
            rng.choice(METHODS),
            rng.choice(CHANNELS),
            rng.choice(CATEGORIES),
            round(rng.lognormvariate(5.0, 0.7), 2),
            TODAY - timedelta(days=89 - day),
        )
        for n, day in enumerate(days)
    )


# ---------------------------------------------------------------- numbers derived from the orders


def window(orders: Iterable[Order], days: int, offset: int = 0) -> list[Order]:
    """Orders from the `days` days ending `offset` days before today."""
    end = TODAY - timedelta(days=offset)
    return [o for o in orders if end - timedelta(days=days) < o.day <= end]


def paid(orders: Iterable[Order]) -> list[Order]:
    return [o for o in orders if o.status == "Paid"]


def metrics(orders: tuple[Order, ...]) -> list[tuple[str, str, float, bool, str]]:
    """(label, value, change %, up is good, hint) for the last 30 days against the 30 before."""
    now, before = window(orders, 30), window(orders, 30, 30)

    def revenue(rows: list[Order]) -> float:
        return sum(o.total for o in paid(rows))

    def ticket(rows: list[Order]) -> float:
        return revenue(rows) / max(1, len(paid(rows)))

    def cancelled(rows: list[Order]) -> float:
        return 100 * sum(o.status == "Cancelled" for o in rows) / max(1, len(rows))

    def change(a: float, b: float) -> float:
        return 100 * (a - b) / b if b else 0.0

    return [
        (
            "Revenue",
            money(revenue(now), cents=False),
            change(revenue(now), revenue(before)),
            True,
            "in the last 30 days",
        ),
        ("Orders", f"{len(now):,}", change(len(now), len(before)), True, "last 30 days"),
        ("Average order", money(ticket(now)), change(ticket(now), ticket(before)), True, "per paid order"),
        (
            "Cancellations",
            percent(cancelled(now), False),
            cancelled(now) - cancelled(before),
            False,
            "points vs. the 30 days before",
        ),
    ]


def revenue_series(orders: tuple[Order, ...], period: str) -> tuple[dict[str, list[int]], list[str]]:
    """Paid revenue per channel: one point per day (7d, 30d) or per week (90d)."""
    days = PERIODS[period]
    step = 1 if days <= 30 else 7
    count = -(-days // step)
    sums = {channel: [0.0] * count for channel in CHANNELS}
    for o in paid(window(orders, days)):
        sums[o.channel][count - 1 - (TODAY - o.day).days // step] += o.total
    labels = [(TODAY - timedelta(days=step * (count - 1 - i))).strftime("%d/%m") for i in range(count)]
    return {channel: [round(v) for v in values] for channel, values in sums.items()}, labels


def share(orders: tuple[Order, ...], attr: str, names: tuple[str, ...]) -> list[tuple[str, float]]:
    totals = dict.fromkeys(names, 0.0)
    for o in paid(orders):
        totals[getattr(o, attr)] += o.total
    return [(name, round(total)) for name, total in totals.items()]
