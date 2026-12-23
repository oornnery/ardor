"""Sample transactions and the sums the pages show. No UI and no State here."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

CURRENCIES = {"USD": "US dollar", "EUR": "Euro", "GBP": "Pound", "BRL": "Real"}
CENT = Decimal("0.01")
MAX_AMOUNT = Decimal(1_000_000)
INCOME = "income"


@dataclass(frozen=True, slots=True)
class Category:
    title: str
    icon: str
    share: int  # percent of the monthly budget


CATEGORIES = {
    "groceries": Category("Groceries", "shopping-cart", 25),
    "dining": Category("Dining", "utensils", 15),
    "transport": Category("Transport", "bus", 10),
    "bills": Category("Bills", "plug", 20),
    "health": Category("Health", "heart-pulse", 10),
    "shopping": Category("Shopping", "shopping-bag", 10),
    "leisure": Category("Leisure", "ticket", 10),
}
INCOME_CATEGORY = Category("Income", "banknote", 0)


@dataclass(frozen=True, slots=True)
class Transaction:
    id: int
    day: date
    category: str
    note: str
    amount: Decimal  # negative is money out

    @property
    def kind(self) -> Category:
        return CATEGORIES.get(self.category, INCOME_CATEGORY)

    @property
    def title(self) -> str:
        return self.note or self.kind.title


@dataclass(frozen=True, slots=True)
class Budget:
    """What one category spent in the month, against its part of the monthly budget."""

    category: str
    spent: Decimal
    limit: Decimal

    @property
    def percent(self) -> int:
        return int(self.spent * 100 / self.limit)


OPENING_BALANCE = Decimal("3180.40")
# (days ago, category, note, amount)
SAMPLE = (
    (0, "groceries", "Green Valley Market", "-64.18"),
    (0, "dining", "Corner Bakery", "-7.40"),
    (1, "transport", "Metro card", "-25.00"),
    (1, "dining", "Noodle House", "-31.60"),
    (2, "leisure", "City Cinema", "-24.00"),
    (2, "groceries", "Farmers market", "-38.75"),
    (3, "shopping", "Winter jacket", "-189.90"),
    (4, "health", "Central Pharmacy", "-18.35"),
    (4, "dining", "Lunch with Ana", "-42.80"),
    (5, "transport", "Taxi to the airport", "-36.20"),
    (6, "groceries", "Green Valley Market", "-82.44"),
    (7, "bills", "Electricity", "-74.12"),
    (8, INCOME, "Salary", "3250.00"),
    (8, "bills", "Internet", "-49.90"),
    (9, "dining", "Pizzeria Napoli", "-38.50"),
    (10, "leisure", "Concert tickets", "-90.00"),
    (11, "groceries", "Green Valley Market", "-71.06"),
    (12, "health", "Dentist", "-85.00"),
    (13, "bills", "Water", "-31.48"),
    (14, "transport", "Train to the coast", "-44.00"),
    (15, "bills", "Phone plan", "-25.00"),
    (16, "dining", "Coffee beans", "-16.90"),
    (17, "shopping", "Desk lamp", "-59.99"),
    (18, "groceries", "Farmers market", "-29.30"),
    (20, "bills", "Home insurance", "-180.00"),
    (21, "transport", "Metro card", "-25.00"),
    (23, "groceries", "Green Valley Market", "-77.63"),
    (25, "leisure", "Swimming pool pass", "-35.00"),
    (27, "dining", "Birthday dinner", "-68.20"),
    (30, INCOME, "Bicycle sold", "140.00"),
    (33, "shopping", "Running shoes", "-94.50"),
    (36, "groceries", "Green Valley Market", "-88.12"),
    (38, INCOME, "Salary", "3250.00"),
    (38, "bills", "Internet", "-49.90"),
)


def sample(today: date) -> tuple[Transaction, ...]:
    """The transactions of the last weeks, newest first."""
    return tuple(
        Transaction(len(SAMPLE) - i, today - timedelta(days=ago), category, note, Decimal(amount))
        for i, (ago, category, note, amount) in enumerate(SAMPLE)
    )


def parse_amount(text: str) -> Decimal | None:
    """`"12,5"` → `Decimal("12.50")`; `None` when it is not an amount of money above zero."""
    try:
        amount = Decimal(text.strip().replace(",", "."))
    except InvalidOperation:
        return None
    if not amount.is_finite() or not CENT <= amount <= MAX_AMOUNT:
        return None
    return amount.quantize(CENT)


def balance(transactions: Iterable[Transaction]) -> Decimal:
    return OPENING_BALANCE + sum(t.amount for t in transactions)


def in_month(transactions: Iterable[Transaction], day: date) -> tuple[Transaction, ...]:
    return tuple(t for t in transactions if (t.day.year, t.day.month) == (day.year, day.month))


def spent(transactions: Iterable[Transaction]) -> Decimal:
    return -sum((t.amount for t in transactions if t.amount < 0), Decimal(0))


def budgets(transactions: Iterable[Transaction], month: date, total: int) -> tuple[Budget, ...]:
    """One per category, in the order of `CATEGORIES`."""
    rows = in_month(transactions, month)
    return tuple(
        Budget(name, spent(t for t in rows if t.category == name), Decimal(total * category.share) / 100)
        for name, category in CATEGORIES.items()
    )


def daily_spending(transactions: Iterable[Transaction], today: date, days: int = 7) -> tuple[tuple[date, Decimal], ...]:
    """What was spent on each of the last `days`, oldest first."""
    rows = tuple(transactions)
    span = [today - timedelta(days=ago) for ago in reversed(range(days))]
    return tuple((day, spent(t for t in rows if t.day == day)) for day in span)


def search(transactions: Iterable[Transaction], text: str, category: str | None) -> tuple[Transaction, ...]:
    words = text.casefold().split()
    return tuple(
        t
        for t in transactions
        if category in (None, t.category) and all(w in f"{t.title} {t.kind.title}".casefold() for w in words)
    )
