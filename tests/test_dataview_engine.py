"""The DataView engine without a view: public names, no window needed, rollups over formulas, and cycles."""

import ast
import multiprocessing
import sys
from datetime import date
from pathlib import Path

from dataview_data import FIELDS, ROWS

import ardor
from ardor import DataField, DataFilter, DataQuery
from ardor.components.dataview_formula import CYCLE, ERR

WORK = (
    {"id": 1, "title": "Landing", "project": 1, "hours": 10, "rate": 5},
    {"id": 2, "title": "Checkout", "project": 1, "hours": 2, "rate": 50},
    {"id": 3, "title": "Push", "project": 2, "hours": 4, "rate": 10},
    {"id": 4, "title": "Idea", "project": None, "hours": 1, "rate": 1},
)
PROJECTS = ({"id": 1, "name": "Site"}, {"id": 2, "name": "App"}, {"id": 3, "name": "Empty"})
WORK_FIELDS = (
    DataField("title"),
    DataField("project", type="relation", to=PROJECTS, to_label="name"),
    DataField("hours", type="number"),
    DataField("rate", type="number"),
    DataField("total", type="formula", formula="hours * rate"),
)


def test_the_engine_names_are_public_and_work_without_a_view():
    recs = ardor.read_records(ROWS, FIELDS)
    query = DataQuery(filters=(DataFilter("due", "this_week"),), sort=(("hours", "desc"),))
    assert [r.key for r in ardor.apply_query(recs, FIELDS, query, today=date(2026, 5, 6))] == [2, 1, 3]
    groups = ardor.group_records(recs, FIELDS[1])
    assert [(v, [r.key for r in rs]) for v, _, rs in groups] == [
        ("To do", [1, 3]),
        ("Doing", [4]),
        ("Done", [2, 5]),
        (None, [6]),
    ]
    assert ardor.rollup_values("sum", [1, 2, None]) == 3
    assert ardor.evaluate_formula("a + 1", {"a": 2}) == 3
    assert isinstance(recs[0], ardor.Record)


def test_apply_query_refuses_a_query_that_does_not_fit_the_fields():
    import pytest

    recs = ardor.read_records(ROWS, FIELDS)
    with pytest.raises(ValueError, match="unknown field"):
        ardor.apply_query(recs, FIELDS, DataQuery(filters=(DataFilter("nope", "eq", 1),)))


ENGINE = [
    "dataview_engine",
    "dataview_query",
    "dataview_conditions",
    "dataview_dates",
    "dataview_sort",
    "dataview_records",
    "dataview_fields",
    "dataview_formula",
    "dataview_filter_tree",
    "dataview_csv",
    "dataview_spec",
]
FORBIDDEN = {"transport", "session", "app", "effects", "PySide6", "webview", "qtpy", "PyQt6"}


def test_the_engine_modules_import_nothing_of_the_page_or_a_window():
    folder = Path(ardor.__file__).parent / "components"
    for name in ENGINE:
        for node in ast.walk(ast.parse((folder / f"{name}.py").read_text())):
            if isinstance(node, ast.ImportFrom):
                parts = [*(node.module or "").split("."), *(a.name for a in node.names if node.level == 2)]
            elif isinstance(node, ast.Import):
                parts = [p for a in node.names for p in a.name.split(".")]
            else:
                continue
            assert not FORBIDDEN & set(parts), f"{name} imports {parts}"


def _use_the_engine() -> None:
    """Runs in a fresh interpreter: reading and querying rows must not bring in a window toolkit."""
    fields = [ardor.DataField("a")]
    recs = ardor.read_records([{"id": 1, "a": "x"}], fields)
    assert [r.key for r in ardor.apply_query(recs, fields, DataQuery(search="x"))] == [1]
    loaded = {name.split(".")[0] for name in sys.modules}
    assert not loaded & {"PySide6", "PyQt6", "PyQt5", "webview", "qtpy"}, loaded


def test_using_the_engine_opens_no_window_and_loads_no_qt():
    child = multiprocessing.get_context("spawn").Process(target=_use_the_engine)
    child.start()
    child.join(60)
    assert child.exitcode == 0


# ---------------------------------------------------------------- rollup over a formula of the other table


def test_a_reverse_rollup_sums_a_formula_column_of_the_related_table():
    fields = (
        DataField("name"),
        DataField("spend", type="rollup", reverse=(WORK, "project"), field="total", fn="sum", to_fields=WORK_FIELDS),
        DataField("biggest", type="rollup", reverse=(WORK, "project"), field="total", fn="max", to_fields=WORK_FIELDS),
    )
    recs = {r.key: r.values for r in ardor.read_records(PROJECTS, fields)}
    assert (recs[1]["spend"], recs[1]["biggest"]) == (150, 100)  # 10*5 + 2*50
    assert recs[2]["spend"] == 40
    assert recs[3]["spend"] is None  # no rows to sum up


def test_a_relation_rollup_reads_a_formula_of_the_rows_it_points_at():
    people = ({"id": "a", "name": "Ann", "hours": 3, "rate": 10}, {"id": "b", "name": "Ben", "hours": 1, "rate": 20})
    person_fields = (
        DataField("name"),
        DataField("hours", type="number"),
        DataField("rate", type="number"),
        DataField("cost", type="formula", formula="hours * rate"),
    )
    fields = (
        DataField("title"),
        DataField("team", type="relation", to=people, to_label="name", many=True),
        DataField("cost", type="rollup", relation="team", field="cost", fn="sum", to_fields=person_fields),
        DataField("double", type="formula", formula="cost * 2"),
    )
    (row,) = (r.values for r in ardor.read_records([{"id": 1, "title": "T", "team": ("a", "b")}], fields))
    assert (row["cost"], row["double"]) == (50, 100)


def test_a_rollup_without_to_fields_still_reads_the_stored_field():
    fields = (DataField("name"), DataField("hours", type="rollup", reverse=(WORK, "project"), field="hours", fn="sum"))
    assert {r.key: r.values["hours"] for r in ardor.read_records(PROJECTS, fields)} == {1: 12, 2: 4, 3: None}


A_ROWS = ({"id": 1, "own": 5},)
B_ROWS = ({"id": 1, "a": 1},)
A_FIELDS = (
    DataField("own", type="number"),
    DataField("b_sum", type="rollup", reverse=(B_ROWS, "a"), field="b_total", fn="sum", to_fields=lambda: B_FIELDS),
    DataField("a_total", type="formula", formula="own + b_sum"),
)
B_FIELDS = (
    DataField("a", type="relation", to=A_ROWS, to_label="own"),
    DataField("a_sum", type="rollup", relation="a", field="a_total", fn="sum", to_fields=lambda: A_FIELDS),
    DataField("b_total", type="formula", formula="a_sum + 1"),
)


def test_two_tables_that_read_each_other_show_the_error_state_and_never_recurse():
    (a,) = (r.values for r in ardor.read_records(A_ROWS, A_FIELDS))
    (b,) = (r.values for r in ardor.read_records(B_ROWS, B_FIELDS))
    assert a["b_sum"] is CYCLE
    assert a["a_total"] is CYCLE
    assert b["a_sum"] is CYCLE
    assert b["b_total"] is CYCLE
    assert ERR != CYCLE


def test_a_rollup_hands_on_the_error_of_the_cell_it_reads():
    assert ardor.rollup_values("sum", [1, CYCLE]) is CYCLE
    assert ardor.rollup_values("sum", [1, "text"]) is ERR
    assert ardor.rollup_values("count", [1, CYCLE]) == 2
