"""DataGrid and DataView windows: past a row count only the count goes to the page, the rows come by slice."""

import json
from typing import cast

import pytest

from ardor import App, DataField, DataGrid, DataQuery, DataView, GridColumn, GridEdit, RowChange, State, Text, ViewSpec
from ardor.components.grid import MAX_SLICE, WINDOW_ROWS
from ardor.testing import Tester

TOTAL = WINDOW_ROWS + 100
COLUMNS = (GridColumn("title", "Title"), GridColumn("hours", "Hours", "number"))


class Sheet(State):
    rows: tuple[dict, ...] = tuple({"id": i, "title": f"Row {i}", "hours": i} for i in range(TOTAL))
    edits: int = 0
    deleted: tuple[int, ...] = ()

    def edit(self, edit: GridEdit) -> None:
        self.rows = edit.apply(self.rows)
        self.edits += 1

    def delete(self, ids: tuple[int, ...]) -> None:
        self.deleted = ids
        self.rows = tuple(r for r in self.rows if r["id"] not in ids)


def view(s: Sheet):
    yield DataGrid(s.rows, COLUMNS, on_edit=Sheet.edit, on_delete=Sheet.delete, key="g")


def grid_of(t: Tester, key: str = "g") -> DataGrid:
    return cast(DataGrid, t.find(key))


def make() -> Tester:
    return Tester(App(Sheet(), view))


def test_a_long_grid_sends_the_count_and_no_rows():
    props = make().find("g").props
    assert props["windowed"] is True
    assert props["count"] == TOTAL
    assert "rows" not in props


def test_a_short_grid_keeps_its_rows_and_window_can_be_forced_either_way():
    few = tuple({"id": i, "title": "x"} for i in range(3))

    def two(s: Sheet):
        yield DataGrid(few, COLUMNS, key="plain")
        yield DataGrid(few, COLUMNS, window=True, key="forced")
        yield DataGrid(s.rows, COLUMNS, window=False, key="whole")

    t = Tester(App(Sheet(), two))
    assert "rows" in t.find("plain").props
    assert t.find("forced").props["count"] == 3
    assert len(t.find("whole").props["rows"]) == TOTAL


def test_slice_gives_the_rows_asked_and_never_more_than_the_limit():
    grid = grid_of(make())
    got = grid.slice_rows(5, 8)
    assert [r["id"] for r in got["rows"]] == [5, 6, 7]
    assert got["rows"][0]["v"] == {"title": "Row 5", "hours": 5}
    assert got["count"] == TOTAL
    assert len(grid.slice_rows(0, 10 * MAX_SLICE)["rows"]) == MAX_SLICE
    assert grid.slice_rows(TOTAL - 1, TOTAL + 50)["rows"][0]["id"] == TOTAL - 1
    assert grid.slice_rows(-4, 2)["rows"][0]["id"] == 0


@pytest.mark.parametrize("bad", [("a", 3), (None, None), (1.5, 4), (True, 3)])
def test_slice_ignores_what_is_not_a_whole_number(bad):
    assert grid_of(make()).slice_rows(*bad)["rows"] == []


def test_edit_of_a_row_outside_the_window_is_checked_and_applied():
    t = make()
    t.send("g", "edit", [[TOTAL - 1, "title", "Last"]])
    assert t.state.rows[-1]["title"] == "Last"
    t.send("g", "edit", [[TOTAL + 5, "title", "x"]])
    assert t.state.edits == 1


def test_the_version_changes_when_the_rows_change_so_the_page_asks_again():
    t = make()
    before = t.find("g").props["version"]
    t.send("g", "edit", [[3, "hours", 99]])
    assert t.find("g").props["version"] != before
    assert grid_of(t).slice_rows(3, 4)["rows"][0]["v"]["hours"] == 99


def test_select_all_deletes_every_row_but_the_ones_left_out():
    t = make()
    t.send("g", "delete", {"all": [2, 4]})
    assert sorted(t.state.rows, key=lambda r: r["id"])[0]["id"] == 2
    assert [r["id"] for r in t.state.rows] == [2, 4]
    assert len(t.state.deleted) == TOTAL - 2


def test_delete_of_ticked_ids_drops_the_ones_that_left_the_rows():
    t = make()
    t.send("g", "delete", [1, 2, 10_000_000])
    assert t.state.deleted == (1, 2)


@pytest.mark.parametrize("bad", [[], "all", {"all": "x"}, {"all": [True]}, [10_000_000], {"every": []}, [True]])
def test_a_bad_delete_is_refused(bad):
    t = make()
    t.send("g", "delete", bad)
    assert t.state.deleted == ()
    assert len(t.state.rows) == TOTAL


# ---------------------------------------------------------------- DataView


class Tasks(State):
    rows: tuple[dict, ...] = tuple({"id": i, "title": f"Task {i}", "hours": i % 40} for i in range(5 * WINDOW_ROWS))
    query: DataQuery = DataQuery()

    def change(self, change: RowChange) -> None:
        self.rows = change.apply(self.rows)


def tasks(s: Tasks):
    fields = (DataField("title"), DataField("hours", type="number"))
    yield DataView(s.rows, fields, views=[ViewSpec("table")], query=Tasks.query, on_change=Tasks.change, key="dv")


def test_a_filter_change_over_many_rows_sends_a_small_patch():
    t = Tester(App(Tasks(), tasks))
    seen = len(t.transport.messages)
    t.send("dv-search", "change", "Task 1")
    sent = len(json.dumps(t.transport.messages[seen:]))
    assert sent < 2000
    grid = grid_of(t, "dv-table")
    assert grid.props["count"] == len([r for r in Tasks().rows if "Task 1" in r["title"]])
    assert grid.slice_rows(0, 3)["rows"][0]["id"] == 1


def test_a_cell_edit_in_the_window_reaches_the_app_as_a_row_change():
    t = Tester(App(Tasks(), tasks))
    t.send("dv-table", "edit", [[7, "hours", 3]])
    assert t.state.rows[7]["hours"] == 3


def test_a_windowed_grid_takes_a_footer_too():
    def footed(s: Sheet):
        yield DataGrid(s.rows, COLUMNS, Text("Total", key="foot"), key="g")

    t = Tester(App(Sheet(), footed))
    assert t.find("g").props["windowed"] is True
    assert t.find("foot").props["text"] == "Total"
