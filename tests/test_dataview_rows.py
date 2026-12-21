"""DataView: adding and deleting rows from the table, the board, the list, the gallery and the calendar."""

from typing import Any

import pytest
from dataview_data import FIELDS, ROWS, VIEWS

from ardor import App, DataView, State, ViewSpec
from ardor.testing import Tester


class Db(State):
    rows: tuple[dict, ...] = ROWS
    view: str = "table"
    added: tuple[dict, ...] = ()
    plain_adds: int = 0
    deleted: tuple[Any, ...] = ()

    def add(self, defaults: dict) -> None:
        self.added = (*self.added, defaults)

    def add_plain(self) -> None:  # a handler that does not ask for the defaults
        self.plain_adds += 1

    def delete(self, keys: tuple) -> None:
        self.deleted = (*self.deleted, keys)


def make(*, add=Db.add, delete=Db.delete, views=VIEWS) -> Tester:
    def page(s: Db):
        yield DataView(s.rows, FIELDS, views=views, view=Db.view, on_add=add, on_delete=delete, key="dv")

    return Tester(App(Db(), page))


def test_the_table_has_a_new_row_that_adds_with_no_defaults():
    t = make()
    assert t.find("dv-table").props["addable"] is True
    t.send("dv-table", "add")
    assert t.state.added == ({},)


def test_a_handler_that_takes_only_the_state_still_works():
    t = make(add=Db.add_plain)
    t.send("dv-table", "add")
    assert t.state.plain_adds == 1


def test_a_board_column_adds_a_row_with_the_value_of_that_column():
    t = make()
    t.send("dv-views", "change", "board")
    t.send("dv-board", "add", "Done")
    t.send("dv-board", "add", "")  # the column of the rows with no status
    assert t.state.added == ({"status": "Done"}, {"status": None})


def test_a_board_refuses_a_column_that_does_not_exist():
    t = make()
    t.send("dv-views", "change", "board")
    t.send("dv-board", "add", "Nope")
    t.send("dv-board", "add", 3)
    assert t.state.added == ()


def test_an_empty_calendar_day_adds_a_row_dated_that_day():
    t = make()
    t.send("dv-views", "change", "calendar")
    t.send("dv-calendar", "create", "2026-05-09")
    assert [d["due"].isoformat() for d in t.state.added] == ["2026-05-09"]
    t.send("dv-calendar", "create", "soon")
    assert len(t.state.added) == 1


def test_the_list_adds_in_a_group_with_the_value_of_the_group():
    t = make()
    t.send("dv-views", "change", "list")
    t.send("new-Doing", "click")
    assert t.state.added == ({"status": "Doing"},)


def test_a_list_without_groups_and_the_gallery_have_one_new_button():
    t = make(views=(ViewSpec("list"), ViewSpec("gallery")))
    t.send("new-", "click")
    t.send("dv-views", "change", "gallery")
    t.send("dv-new", "click")
    assert t.state.added == ({}, {})


def test_without_on_add_and_on_delete_there_is_nothing_to_add_or_delete():
    def page(s: Db):
        yield DataView(s.rows, FIELDS, views=VIEWS, view=Db.view, key="dv")

    t = Tester(App(Db(), page))
    props = t.find("dv-table").props
    assert not props.get("addable")
    assert not props.get("deletable")


def test_deleting_one_row_reaches_the_handler_at_once():
    t = make()
    t.send("dv-table", "delete", [2])
    assert t.state.deleted == ((2,),)
    assert not t.dialogs


def test_deleting_several_rows_asks_first_and_deletes_only_on_yes():
    t = make()
    t.send("dv-table", "delete", [1, 3])
    assert t.dialogs[-1]["kind"] == "confirm"
    assert "2 rows" in t.dialogs[-1]["message"]
    assert t.state.deleted == ()
    t.answer("no")
    assert t.state.deleted == ()
    t.send("dv-table", "delete", [1, 3])
    t.answer("yes")
    assert t.state.deleted == ((1, 3),)


@pytest.mark.parametrize("bad", [[], [99], "1", [True], [1, 1], None])
def test_a_delete_of_rows_that_are_not_there_is_refused(bad):
    t = make()
    t.send("dv-table", "delete", bad)
    assert t.state.deleted == ()
    assert not t.dialogs
