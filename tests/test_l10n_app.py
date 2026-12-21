"""The locale reaches the views: defaults stay as they were, `App(locale=, labels=)` and `set_locale` change them."""

from datetime import date, datetime

import pytest

from ardor import App, Button, DataTable, Locale, State, TableColumn, TableState, Text, set_locale
from ardor.testing import Tester

COLUMNS = (
    TableColumn("name", "Name"),
    TableColumn("total", "Total", format="money"),
    TableColumn("day", "Day", format="date"),
    TableColumn("at", "At", format="datetime"),
)
ROWS = ({"name": "a", "total": 1234.5, "day": date(2026, 12, 21), "at": datetime(2026, 12, 21, 15, 5)},)


class Demo(State):
    table: TableState = TableState()

    def go_pt(self) -> None:
        set_locale("pt-BR")


def view(s: Demo):
    yield DataTable(ROWS, COLUMNS, state=Demo.table, key="dt")
    yield Button("Portuguese", on_click=Demo.go_pt, key="go")
    yield Text("x", key="x")


def first_row(t: Tester) -> dict:
    return t.session.rows(t.find("dt-table").id, 0, 1)["rows"][0]  # the way the page asks, in the app's locale


def test_without_a_locale_dates_keep_their_old_text():
    row = first_row(Tester(App(Demo(), view)))
    assert (row["day"], row["at"]) == ("21/12/2026", "21/12/2026 15:05")


def test_money_and_footer_follow_the_locale_and_the_labels():
    t = Tester(App(Demo(), view, locale="pt-BR", labels={"table.selected_count": "{picked}/{count} picked"}))
    assert first_row(t)["total"] == "R$\xa01.234,50"
    assert "0/1 picked" in t.texts()


def test_an_unknown_label_key_is_refused_with_the_close_ones():
    with pytest.raises(ValueError, match=r"table\.selected_count"):
        App(Demo(), view, labels={"table.selected_cnt": "x"})


def test_set_locale_draws_the_views_again():
    t = Tester(App(Demo(), view))
    assert first_row(t)["total"] == "$1,234.50"
    t.click("go")
    assert first_row(t)["total"] == "R$\xa01.234,50"
    assert "0 de 1 linha(s) selecionada(s)." in t.texts()


def test_locale_accepts_a_locale_or_a_tag():
    assert App(Demo(), view, locale=Locale.of("de")).l10n.locale == App(Demo(), view, locale="de").l10n.locale
