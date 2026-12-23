"""Activity: every transaction by day, with search and a category filter."""

from __future__ import annotations

from itertools import groupby

from ardor import Button, Column, Empty, Fit, Input, Row, Text

from ..components.group import group
from ..components.touch import TOUCH, choices
from ..components.transaction_row import day_name, transaction_row
from ..data import CATEGORIES, INCOME, INCOME_CATEGORY, search
from ..state import Pocket

WIDE = 640  # px: the chips wrap instead of sliding, for a mouse


def category_filter(s: Pocket, *, scroll: bool, key: str) -> Row:
    kinds = {**CATEGORIES, INCOME: INCOME_CATEGORY}
    return choices(
        [(None, "All", None), *((name, c.title, c.icon) for name, c in kinds.items())],
        s.category,
        Pocket.pick_category,
        scroll=scroll,
        key=key,
    )


def filters(s: Pocket):
    with Column(gap=3):
        yield Input(
            s.query,
            type="search",
            icon="search",
            placeholder="Search transactions",
            aria_label="Search transactions",
            clearable=True,
            size="lg",
            key="search",
        )
        yield Fit(
            {
                0: category_filter(s, scroll=True, key="filter"),
                WIDE: category_filter(s, scroll=False, key="filter-wide"),
            }
        )


def activity_page(s: Pocket):
    yield filters(s)
    found = search(s.transactions, s.query.value, s.category)
    if not found:
        with Empty(
            icon="search-x", title="No transactions found", description="Try another word or category.", key="empty"
        ):
            yield Button("Clear filters", variant="outline", height=TOUCH, on_click=Pocket.clear_filters)
    for day, entries in groupby(found, key=lambda t: t.day):
        rows = tuple(entries)
        yield group(
            day_name(day, s.today),
            [transaction_row(s, entry) for entry in rows],
            end=Text(s.money(sum(t.amount for t in rows), signed=True), size="sm", muted=True),
            key=f"day-{day}",
        )
