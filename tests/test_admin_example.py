"""The admin example: switch screens, cancel an order and add customers (invalid and valid)."""

import importlib.util
import sys
from pathlib import Path

from ardor import App
from ardor.testing import Tester

PATH = Path(__file__).resolve().parent.parent / "examples" / "admin.py"


def load():
    spec = importlib.util.spec_from_file_location("example_admin", PATH)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


admin = load()


def open_app() -> Tester:
    return Tester(App(admin.Admin(), pages=admin.PAGES, layout=admin.shell))


def test_switch_screens_from_sidebar_and_palette():
    t = open_app()
    for title, page in (
        ("Orders", "orders"),
        ("Customers", "customers"),
        ("Report", "report"),
        ("Settings", "settings"),
    ):
        t.click(title)
        assert t.page == page
    t.close()


def test_period_changes_chart_data():
    t = open_app()
    before = t.find("revenue-chart").props["svg"]
    t.change("period", "7d")
    assert t.state.period == "7d"
    assert t.find("revenue-chart").props["svg"] != before
    t.close()


def test_cancel_order_asks_then_changes_status():
    t = open_app()
    t.click("Orders")
    first = t.state.orders[0]
    assert first.status != "Cancelled"
    t.send("orders-table", "action", [0, 3])  # "Cancel order"
    assert t.dialogs[-1]["kind"] == "confirm"
    t.answer("yes")
    assert t.state.orders[0].status == "Cancelled"
    assert t.toasts[-1] == f"Order #{first.number} cancelled"
    t.close()


def test_view_order_opens_sheet():
    t = open_app()
    t.click("Orders")
    t.send("orders-table", "action", [2, 0])  # "View details"
    assert t.state.detail == admin.FIRST_ORDER + 2
    assert t.find("order-sheet").props["open"] is True
    t.close()


def test_new_customer_validates_then_saves():
    t = open_app()
    t.click("Customers")
    t.click("New customer")
    assert t.state.adding
    t.type("new-name", "Maria")
    t.type("new-email", "maria")
    t.send("customer-form", "submit")
    assert t.state.adding  # invalid: stays open, with one error per field
    assert t.find("new-name").props["error"] == "Enter a first and last name."
    assert "valid email" in t.find("new-email").props["error"]
    before = len(t.state.customers)
    t.type("new-name", "Maria Souza")
    t.type("new-email", "maria@example.com")
    t.send("customer-form", "submit")
    assert not t.state.adding
    assert len(t.state.customers) == before + 1
    assert t.state.customers[0].name == "Maria Souza"
    assert t.toasts[-1] == "Maria Souza was added"
    t.close()
