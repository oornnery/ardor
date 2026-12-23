"""The phone example: add and undo an expense, filter, open and delete a transaction, budgets and settings."""

from datetime import date
from decimal import Decimal

import pytest

from ardor.testing import Tester
from examples.pocket.app import build_app
from examples.pocket.data import CATEGORIES, balance, budgets, parse_amount
from examples.pocket.screens import SCREENS

TODAY = date(2026, 12, 23)


def open_app() -> Tester:
    return Tester(build_app(TODAY))


def add(t: Tester, amount: str, category: str, note: str = "") -> None:
    t.click("add-expense")
    t.type("expense-amount", amount)
    t.click(f"expense-category-{category}")
    t.type("expense-note", note)
    t.send("expense-form", "submit")


def test_every_page_opens_from_the_navigation():
    t = open_app()
    for page, (title, _) in SCREENS.items():
        t.click(page)
        assert t.page == page
        assert t.find("title").props["text"] == title
    t.close()


def test_new_expense_updates_the_pages_and_undo_takes_it_back():
    t = open_app()
    before = t.state.transactions
    assert t.find("balance-value").props["text"] == "$8,026.18"
    add(t, "48,5", "health", "Eye exam")
    assert not t.state.adding
    assert t.toasts[-1] == "$48.50 added to Health"
    assert t.find("balance-value").props["text"] == "$7,977.68"
    assert t.state.transactions[0].title == "Eye exam"
    t.click("budgets")
    assert "$151.85 of $240.00" in t.texts()
    t.click_toast_action()
    assert t.state.transactions == before
    t.close()


def test_undo_takes_back_its_own_expense():
    t = open_app()
    add(t, "10", "dining", "First")
    first = [p for p in t.patches if p[0] == "toast"][-1][1]["id"]
    add(t, "20", "dining", "Second")
    t.session.event(first, "done", None, t.name)
    t.settle()
    notes = {e.note for e in t.state.transactions}
    assert "Second" in notes
    assert "First" not in notes
    t.close()


def test_expense_needs_an_amount_and_a_date():
    t = open_app()
    t.click("add-expense")
    t.change("expense-day", "")
    t.send("expense-form", "submit")
    assert t.state.adding
    assert t.find("expense-amount").props["error"] == "Enter an amount above zero."
    assert t.find("expense-day").props["error"] == "Pick a date."
    t.close()


@pytest.mark.parametrize("text", ["", "0", "-3", "0.004", "abc", "NaN", "Infinity", "1e30"])
def test_parse_amount_refuses(text):
    assert parse_amount(text) is None


def test_budget_alert_follows_the_switch():
    t = open_app()
    add(t, "240", "transport")
    toast = [p for p in t.patches if p[0] == "toast"][-1][1]
    assert toast["description"] == "154% of its budget is used."
    t.click("settings")
    t.change("alerts", False)
    t.click("home")
    add(t, "5", "transport")
    toast = [p for p in t.patches if p[0] == "toast"][-1][1]
    assert toast["description"] is None
    t.close()


def test_search_and_category_filter():
    t = open_app()
    t.click("activity")
    t.type("search", "market")
    assert "Farmers market" in t.texts()
    assert "Metro card" not in t.texts()
    t.click("filter-dining")
    assert t.find("empty")
    t.click("Clear filters")
    assert t.state.query.value == ""
    assert t.state.category is None
    t.close()


def test_budget_row_shows_its_transactions():
    t = open_app()
    t.click("budgets")
    t.click("budget-bills")
    assert t.page == "activity"
    assert t.state.category == "bills"
    t.close()


def test_delete_asks_first():
    t = open_app()
    entry = t.state.transactions[0]
    t.click(f"entry-{entry.id}")
    assert t.page == "transaction"
    t.click("delete")
    t.answer("no")
    assert entry in t.state.transactions
    t.click("delete")
    t.answer("yes")
    assert entry not in t.state.transactions
    assert t.page == "activity"
    t.navigate("transaction")  # back in the history
    assert t.find("gone")
    t.close()


def test_settings_change_currency_and_budget():
    t = open_app()
    t.click("settings")
    t.click("money-EUR")
    t.click("budget-plus")
    assert t.find("budget-value").props["text"] == "€2,500.00"
    t.click("theme-dark")
    assert t.state.theme == "dark"
    t.click("home")
    assert t.find("balance-value").props["text"].startswith("€")
    t.close()


def test_categories_share_the_whole_budget():
    state = build_app(TODAY).state
    rows = budgets(state.transactions, TODAY, 2400)
    assert sum(c.share for c in CATEGORIES.values()) == 100
    assert sum(b.limit for b in rows) == 2400
    assert balance(()) + sum(x.amount for x in state.transactions) == Decimal("8026.18")
