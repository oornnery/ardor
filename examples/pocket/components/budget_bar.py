"""How much of a budget is gone: what it is, a bar and what is left."""

from __future__ import annotations

from ardor import Column, Icon, Progress, Row, Spacer, Text

from ..data import CATEGORIES, Budget
from ..state import Pocket


def budget_bar(s: Pocket, budget: Budget):
    left = budget.limit - budget.spent
    category = CATEGORIES[budget.category]
    with Column(gap=2, width="100%"):
        with Row(gap=2):
            yield Icon(category.icon)
            yield Text(category.title, weight="medium")
            yield Spacer()
            yield Text(f"{s.money(budget.spent)} of {s.money(budget.limit)}", size="sm", muted=True)
        yield Progress(min(budget.percent, 100), label=f"{category.title}: {budget.percent}% used")
        if left >= 0:
            yield Text(f"{s.money(left)} left", size="sm", muted=True)
        else:
            yield Text(f"{s.money(-left)} over", size="sm", weight="medium", css={"color": "var(--destructive)"})
