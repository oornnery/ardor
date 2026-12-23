"""The Templates group: each screen opens and its controls change its state."""

from __future__ import annotations

import runpy

import pytest

from ardor.showcase.app import build_app
from ardor.showcase.registry import ordered
from ardor.testing import Tester

SLUGS = ["dashboard", "mail", "settings-screen", "three-panes", "sign-in", "checkout", "feed"]


@pytest.fixture
def t():
    tester = Tester(build_app())
    yield tester
    tester.close()


def test_the_group_lists_the_seven_screens_in_order():
    assert [d.slug for d in ordered("templates")] == SLUGS


def test_dashboard_changes_page_and_period(t):
    t.navigate("dashboard")
    t.send(_first(t, "togglegroup"), "change", "month")
    assert "Week 4" in str(_first(t, "chart").props)
    t.click("Orders")
    assert t.state.dashboard.page == "Orders"


def test_dashboard_sends_an_order(t):
    t.navigate("dashboard")
    table = _first(t, "table")
    t.send(table, "action:0", 0)
    assert t.state.dashboard.orders[0].status == "Sent"


def test_mail_opens_replies_and_archives(t):
    t.navigate("mail")
    t.send(next(n for n in _walk(t.tree) if n.kind == "item" and n.key == 2), "click")
    assert t.state.mail.picked == 2
    assert not next(m for m in t.state.mail.messages if m.id == 2).unread
    t.type("reply", "Paid today.")
    t.click("Send")
    assert next(m for m in t.state.mail.messages if m.id == 2).replies == ("Paid today.",)
    t.send(next(n for n in _walk(t.tree) if n.props.get("tooltip") == "Move to Archive"), "click")
    assert t.state.mail.picked is None
    t.click("Archive")
    assert "Paulo Mendes" in str(t.texts())


def test_settings_save_only_a_valid_change(t):
    t.navigate("settings-screen")
    assert not t.state.settings.changed
    t.type("name", "Clara W.")
    t.click("Save changes")
    assert t.state.settings.saved == ("Clara W.", "clara@example.com")
    t.type("email", "clara")
    assert t.find("Save changes").props["disabled"]


def test_three_panes_open_a_document_and_ignore_a_folder(t):
    t.navigate("three-panes")
    t.send(_first(t, "textarea"), "change", "Short.")
    assert t.state.panes.documents[0].text == "Short."
    t.send(_first(t, "tree"), "pick", "Projects")
    assert t.state.panes.picked == "onboarding"
    t.send(_first(t, "tree"), "pick", "leave")
    assert t.state.panes.picked == "leave"


def test_sign_in_shows_the_errors_then_the_user(t):
    t.navigate("sign-in")
    t.send(_first(t, "form"), "submit")
    assert t.find("email").props["error"] == "Enter your email address"
    t.type("email", "lee@example.com")
    t.type("password", "x")
    t.send(_first(t, "form"), "submit")
    assert "lee@example.com" in t.texts()
    assert t.state.access.password.value == ""


def test_checkout_asks_for_the_address_and_adds_the_total(t):
    t.navigate("checkout")
    t.click("next")
    assert t.state.checkout.step == 0
    assert t.find("name").props["error"] == "Enter the full name"
    for key in ("name", "street", "city", "postcode"):
        t.type(key, "Bath")
    t.click("next")
    t.change("Delivery", "express")
    number = _first(t, "number")
    t.send(number, "change", 2)
    assert t.state.checkout.total == 2 * 89 + 64 + 15
    t.click("next")
    t.click("Pay $257")
    assert "Order placed" in str([n.props.get("title") for n in _walk(t.tree)])


def test_feed_posts_an_entry_and_clears_the_badge(t):
    t.navigate("feed")
    t.click("New entry")
    t.type("note", "Watered the seedlings.")
    t.click("Post")
    assert t.state.feed.entries[0].text == "Watered the seedlings."
    assert not t.state.feed.writing
    t.click("Mentions")
    assert t.state.feed.unread == 0


@pytest.mark.parametrize("slug", SLUGS)
def test_the_code_tab_is_a_module_that_runs(t, slug, tmp_path):
    t.navigate("settings")
    t.change("Starting tab of each demo", "code")
    t.navigate(slug)
    codes = [n.props["text"] for n in _walk(t.tree) if n.kind == "code" and "class " in n.props["text"]]
    assert codes
    for code in codes:
        copied = tmp_path / "copied.py"
        copied.write_text(code)
        runpy.run_path(str(copied))


def _first(t, kind):
    return next(n for n in _walk(t.tree) if n.kind == kind)


def _walk(node):
    yield node
    for child in node.children:
        yield from _walk(child)
