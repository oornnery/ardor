"""Settings: appearance, money and notifications, in groups of rows."""

from __future__ import annotations

from ardor import Button, Column, Row, Switch, Text

from ..components.group import group
from ..components.touch import TOUCH, choices
from ..data import CURRENCIES
from ..state import BUDGET_MAX, BUDGET_MIN, BUDGET_STEP, Pocket

THEMES = (("system", "System", None), ("light", "Light", "sun"), ("dark", "Dark", "moon"))
ROW_PAD = "0.75rem 1rem"


def theme_row(s: Pocket):
    with Column(gap=3, pad=ROW_PAD):
        yield Text("Theme", weight="medium")
        yield choices(THEMES, s.theme, Pocket.pick_theme, key="theme")


def currency_row(s: Pocket):
    with Column(gap=3, pad=ROW_PAD):
        with Row(justify="between"):
            yield Text("Currency", weight="medium")
            yield Text(CURRENCIES[s.currency], size="sm", muted=True)
        yield choices([(code, code, None) for code in CURRENCIES], s.currency, Pocket.pick_currency, key="money")


def budget_row(s: Pocket):
    with Row(justify="between", gap=3, pad=ROW_PAD):
        with Column(gap=1):
            yield Text("Monthly budget", weight="medium")
            yield Text(s.money(s.budget), size="sm", muted=True, key="budget-value")
        with Row(gap=2):
            for icon, step, name, stop in (
                ("minus", -BUDGET_STEP, "Lower the budget", BUDGET_MIN),
                ("plus", BUDGET_STEP, "Raise the budget", BUDGET_MAX),
            ):
                yield Button(
                    icon=icon,
                    variant="outline",
                    width=TOUCH,
                    height=TOUCH,
                    tooltip=name,
                    disabled=s.budget == stop,
                    on_click=Pocket.change_budget,
                    value=step,
                    key=f"budget-{icon}",
                )


def settings_page(s: Pocket):
    yield group("Appearance", [theme_row(s)], key="appearance")
    yield group("Money", [currency_row(s), budget_row(s)], key="budget")
    yield group(
        "Notifications",
        [
            Switch(
                Pocket.alerts,
                "Budget alerts",
                description="Tells you when an expense takes its category to 90% of the budget.",
                pad=ROW_PAD,
                key="alerts",
            )
        ],
        key="notifications",
    )
