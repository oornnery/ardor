"""A windowed DataGrid reads and writes a range of rows in Python, by place: the page holds only the rows in view."""

from datetime import date
from typing import Any

import pytest

from ardor import (
    App,
    DataField,
    DataFilter,
    DataGrid,
    DataQuery,
    DataView,
    GridColumn,
    GridEdit,
    RowChange,
    State,
    ViewSpec,
)
from ardor.components.grid import MAX_RANGE, WINDOW_ROWS
from ardor.testing import Tester

TOTAL = 2 * WINDOW_ROWS
COLUMNS = (
    GridColumn("title", "Title"),
    GridColumn("hours", "Hours", "number"),
    GridColumn("done", "Done", "checkbox"),
    GridColumn("due", "Due", "date"),
    GridColumn("tags", "Tags", "multi", options=("a", "b")),
    GridColumn("code", "Code", required=True),
    GridColumn("frozen", "Frozen", editable=False),
)


class Sheet(State):
    rows: tuple[dict, ...] = tuple(
        {
            "id": i,
            "title": f"Row {i}",
            "hours": i,
            "done": True,
            "due": date(2026, 5, 6),
            "tags": ("a", "b"),
            "code": "k",
            "frozen": "f",
        }
        for i in range(TOTAL)
    )
    edits: int = 0

    def edit(self, edit: GridEdit) -> None:
        self.rows = edit.apply(self.rows)
        self.edits += 1


def view(s: Sheet):
    yield DataGrid(s.rows, COLUMNS, on_edit=Sheet.edit, key="g")
    yield DataGrid(s.rows, COLUMNS, key="ro")


def make() -> Tester:
    return Tester(App(Sheet(), view))


def patches(t: Tester, name: str) -> list[Any]:
    return [p[1] for m in t.transport.messages for p in m.get("patches", []) if p[0] == name]


def test_copy_returns_the_tsv_of_rows_the_page_never_loaded():
    t = make()
    t.send("g", "range", {"op": "copy", "rows": [TOTAL - 2, TOTAL - 1], "cols": ["title", "hours", "done", "tags"]})
    assert patches(t, "copy") == [f"Row {TOTAL - 2}\t{TOTAL - 2}\ttrue\ta, b\nRow {TOTAL - 1}\t{TOTAL - 1}\ttrue\ta, b"]


def test_copy_writes_a_date_in_the_locale_order():
    t = make()
    t.send("g", "range", {"op": "copy", "rows": [0, 0], "cols": ["due"]})
    assert patches(t, "copy") == ["06/05/2026"]


def test_paste_edits_rows_far_from_the_page_through_on_edit():
    t = make()
    cells = [[TOTAL - 1, "title", "A"], [TOTAL - 1, "hours", 7], [TOTAL - 2, "title", "B"]]
    t.send("g", "range", {"op": "paste", "cells": cells})
    assert [(r["title"], r["hours"]) for r in t.state.rows[-2:]] == [("B", TOTAL - 2), ("A", 7)]
    assert t.state.edits == 1


@pytest.mark.parametrize(
    "cell",
    [
        [0, "hours", "x"],
        [0, "frozen", "x"],
        [0, "nope", 1],
        [TOTAL, "title", "x"],
        [-1, "title", "x"],
        [True, "title", "x"],
    ],
)
def test_a_pasted_cell_that_does_not_fit_is_refused_and_nothing_is_written(cell):
    t = make()
    t.send("g", "range", {"op": "paste", "cells": [[1, "title", "ok"], cell]})
    assert t.state.edits == 0
    assert t.state.rows[1]["title"] == "Row 1"


def test_clear_empties_every_editable_cell_in_the_range_and_keeps_required_and_read_only_ones():
    t = make()
    keys = ["title", "hours", "done", "due", "tags", "code", "frozen"]
    t.send("g", "range", {"op": "clear", "rows": [TOTAL - 3, TOTAL - 1], "cols": keys})
    last = t.state.rows[-1]
    assert (last["title"], last["hours"], last["done"], last["due"], last["tags"]) == ("", None, False, None, ())
    assert (last["code"], last["frozen"]) == ("k", "f")
    assert t.state.rows[TOTAL - 4]["title"] == f"Row {TOTAL - 4}"
    assert t.state.edits == 1


def test_toggle_sets_every_checkbox_cell_of_the_range_and_skips_other_columns():
    t = make()
    t.send("g", "range", {"op": "toggle", "rows": [TOTAL - 3, TOTAL - 1], "cols": ["title", "done"], "value": False})
    assert [r["done"] for r in t.state.rows[-4:]] == [True, False, False, False]
    assert t.state.rows[-1]["title"] == f"Row {TOTAL - 1}"
    assert t.state.edits == 1


def test_a_read_only_grid_refuses_to_paste_or_clear():
    t = make()
    t.send("ro", "range", {"op": "clear", "rows": [0, 1], "cols": ["title"]})
    t.send("ro", "range", {"op": "paste", "cells": [[0, "title", "x"]]})
    assert t.state.edits == 0
    assert t.state.rows[0]["title"] == "Row 0"


def test_a_range_above_the_cap_is_refused_with_a_toast():
    t = make()
    rows = MAX_RANGE // 2 + 1
    t.send("g", "range", {"op": "clear", "rows": [0, rows - 1], "cols": ["title", "hours"]})
    t.send("g", "range", {"op": "copy", "rows": [0, rows - 1], "cols": ["title", "hours"]})
    t.send("g", "range", {"op": "paste", "cells": [[0, "title", "x"]] * (MAX_RANGE + 1)})
    assert t.state.edits == 0
    assert patches(t, "copy") == []
    assert len(patches(t, "toast")) == 3
    assert patches(t, "toast")[0]["tone"] == "destructive"


@pytest.mark.parametrize(
    "bad",
    [
        None,
        {"op": "cut", "rows": [0, 1], "cols": ["title"]},
        {"op": "copy", "rows": [1, 0], "cols": ["title"]},
        {"op": "copy", "rows": [0, TOTAL], "cols": ["title"]},
        {"op": "copy", "rows": [0, 1.5], "cols": ["title"]},
        {"op": "copy", "rows": [0, 1], "cols": []},
        {"op": "copy", "rows": [0, 1], "cols": ["nope"]},
        {"op": "toggle", "rows": [0, 1], "cols": ["done"], "value": "yes"},
        {"op": "paste", "cells": "x"},
        {"op": "paste", "cells": [[0, "title"]]},
    ],
)
def test_a_bad_range_is_refused(bad):
    t = make()
    t.send("g", "range", bad)
    assert t.state.edits == 0
    assert patches(t, "copy") == []


# ---------------------------------------------------------------- DataView


class Tasks(State):
    rows: tuple[dict, ...] = tuple({"id": i, "title": f"Task {i}", "hours": i % 40} for i in range(TOTAL))
    query: DataQuery = DataQuery()
    changes: tuple[RowChange, ...] = ()

    def change(self, change: RowChange) -> None:
        self.rows = change.apply(self.rows)
        self.changes = (*self.changes, change)


def tasks(s: Tasks):
    fields = (DataField("title"), DataField("hours", type="number"))
    yield DataView(s.rows, fields, views=[ViewSpec("table")], query=Tasks.query, on_change=Tasks.change, key="dv")


def test_a_dataview_paste_over_far_rows_arrives_as_one_checked_row_change():
    t = Tester(App(Tasks(), tasks))
    t.send("dv-table", "range", {"op": "paste", "cells": [[TOTAL - 1, "title", "Z"], [TOTAL - 2, "hours", 5]]})
    assert len(t.state.changes) == 1
    assert [c.row for c in t.state.changes[0].cells] == [TOTAL - 1, TOTAL - 2]
    assert t.state.rows[-1]["title"] == "Z"
    t.send("dv-table", "range", {"op": "paste", "cells": [[0, "hours", "many"]]})
    assert len(t.state.changes) == 1


def test_a_dataview_range_follows_the_filtered_rows():
    t = Tester(App(Tasks(query=DataQuery(filters=(DataFilter("hours", "ge", 10),))), tasks))
    t.send("dv-table", "range", {"op": "copy", "rows": [0, 1], "cols": ["title"]})
    assert patches(t, "copy") == ["Task 10\nTask 11"]


def test_the_grid_goes_back_to_the_top_only_when_the_query_changes():
    t = Tester(App(Tasks(), tasks))
    start = t.find("dv-table").props["reset"]
    t.send("dv-table", "edit", [[3, "title", "Other"]])
    assert t.find("dv-table").props["reset"] == start
    t.send("dv-search", "change", "Task")
    assert t.find("dv-table").props["reset"] != start
