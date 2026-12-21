"""DataView: fields, relations, rollups, formulas, query functions and the five views."""

from datetime import date
from typing import Any

import pytest

from ardor import (
    App,
    DataField,
    DataFilter,
    DataQuery,
    DataView,
    RowChange,
    State,
    ViewSpec,
)
from ardor.components.dataview_formula import CYCLE, ERR
from ardor.components.dataview_query import group_records, shown
from ardor.components.dataview_records import records, rollup
from ardor.testing import Tester
from ardor.tree import iter_nodes

PROJECTS = ({"id": 1, "name": "Alpha"}, {"id": 2, "name": "Beta"})
PEOPLE = ({"id": "a", "name": "Ann", "role": "Dev"}, {"id": "b", "name": "Ben", "role": "Ops"})


def make_rows() -> tuple[dict, ...]:
    return (
        {
            "id": 1,
            "title": "Write",
            "status": "To do",
            "due": date(2026, 5, 4),
            "done": False,
            "hours": 3,
            "project": 1,
        },
        {
            "id": 2,
            "title": "Fix bug",
            "status": "Done",
            "due": date(2026, 5, 9),
            "done": True,
            "hours": 5,
            "project": 1,
        },
        {"id": 3, "title": "Ship", "status": "To do", "due": None, "done": False, "hours": None, "project": 2},
        {
            "id": 4,
            "title": "Plan",
            "status": "Doing",
            "due": date(2026, 5, 2),
            "done": False,
            "hours": 2,
            "project": None,
        },
    )


FIELDS = (
    DataField("title"),
    DataField("status", type="select", options=("To do", "Doing", "Done")),
    DataField("due", type="date"),
    DataField("done", type="checkbox"),
    DataField("hours", type="number"),
    DataField("project", type="relation", to=PROJECTS),
)
BY_NAME = {f.name: f for f in FIELDS}
VIEWS = (
    ViewSpec("table"),
    ViewSpec("board", group_by="status"),
    ViewSpec("list", group_by="status"),
    ViewSpec("gallery"),
    ViewSpec("calendar", date="due"),
)


def keys(recs) -> list:
    return [r.key for r in recs]


def run(rows, query: DataQuery | None = None):
    return shown(records(rows, FIELDS), BY_NAME, query or DataQuery())


# ---------------------------------------------------------------- query functions


def test_search_matches_any_field_ignoring_case():
    assert keys(run(make_rows(), DataQuery(search="BUG"))) == [2]
    assert keys(run(make_rows(), DataQuery(search="alpha"))) == [1, 2]  # the label of a relation
    assert keys(run(make_rows(), DataQuery(search="2026-05-02"))) == [4]


def test_filters_must_all_hold():
    f = (DataFilter("status", "eq", "To do"), DataFilter("done", "eq", False))
    assert keys(run(make_rows(), DataQuery(filters=f))) == [1, 3]
    assert keys(run(make_rows(), DataQuery(filters=(DataFilter("done", "eq", True),)))) == [2]
    assert keys(run(make_rows(), DataQuery(filters=(DataFilter("title", "contains", "SH"),)))) == [3]
    assert keys(run(make_rows(), DataQuery(filters=(DataFilter("project", "eq", 1),)))) == [1, 2]


def test_date_range_filter_keeps_days_inside_and_drops_empty_ones():
    both = DataFilter("due", "range", (date(2026, 5, 3), date(2026, 5, 9)))
    assert keys(run(make_rows(), DataQuery(filters=(both,)))) == [1, 2]
    assert keys(run(make_rows(), DataQuery(filters=(DataFilter("due", "range", (None, date(2026, 5, 3))),)))) == [4]
    assert keys(run(make_rows(), DataQuery(filters=(DataFilter("hours", "range", (3, None)),)))) == [1, 2]


def test_sort_puts_empty_values_last_in_both_directions():
    assert keys(run(make_rows(), DataQuery(sort="hours"))) == [4, 1, 2, 3]
    assert keys(run(make_rows(), DataQuery(sort="hours", desc=True))) == [2, 1, 4, 3]
    assert keys(run(make_rows(), DataQuery(sort="due"))) == [4, 1, 2, 3]
    assert keys(run(make_rows(), DataQuery(sort="title"))) == [2, 4, 3, 1]


def test_group_follows_option_order_and_ends_with_rows_without_a_value():
    groups = group_records(records(make_rows(), FIELDS), BY_NAME["status"])
    assert [(v, [r.key for r in rs]) for v, _, rs in groups] == [("To do", [1, 3]), ("Doing", [4]), ("Done", [2])]
    by_project = group_records(records(make_rows(), FIELDS), BY_NAME["project"])
    assert [(label, [r.key for r in rs]) for _, label, rs in by_project] == [
        ("Alpha", [1, 2]),
        ("Beta", [3]),
        ("No project", [4]),
    ]


def test_filter_ops_and_values_are_checked():
    op: Any = "like"
    with pytest.raises(ValueError, match="unknown filter op"):
        DataFilter("title", op, "x")
    with pytest.raises(ValueError, match="range filter"):
        DataFilter("due", "range", date(2026, 1, 1))


# ---------------------------------------------------------------- fields, relations, rollups, formulas


def test_relation_accepts_known_keys_and_refuses_the_rest():
    one = BY_NAME["project"]
    assert one.clean(2) == 2
    assert one.clean(None) is None
    for bad in (9, "1", [1], (1, 2), True, {"a": 1}):
        with pytest.raises(ValueError, match="relation"):
            one.clean(bad)
    many = DataField("team", type="relation", to=PEOPLE, many=True)
    assert many.clean(("a", "b")) == ("a", "b")
    assert many.clean(()) == ()
    for bad in (("a", "a"), ("z",), "z"):
        with pytest.raises(ValueError, match="relation"):
            many.clean(bad)


def test_relation_labels_and_keys_must_be_unique():
    with pytest.raises(ValueError, match="labels"):
        DataField("p", type="relation", to=({"id": 1, "name": "x"}, {"id": 2, "name": "x"}))
    with pytest.raises(ValueError, match="keys"):
        DataField("p", type="relation", to=({"id": 1, "name": "x"}, {"id": 1, "name": "y"}))


def test_each_type_validates_the_value_for_its_field():
    status = BY_NAME["status"]
    assert status.clean("Done") == "Done"
    assert status.clean("") is None
    with pytest.raises(ValueError, match="not an option"):
        status.clean("Nope")
    assert BY_NAME["due"].clean(date(2026, 1, 2)) == date(2026, 1, 2)
    with pytest.raises(ValueError, match="invalid date"):
        BY_NAME["due"].clean("2026-01-02")
    with pytest.raises(ValueError, match="invalid number"):
        BY_NAME["hours"].clean(float("nan"))
    with pytest.raises(ValueError, match="invalid checkbox"):
        BY_NAME["done"].clean(1)
    with pytest.raises(ValueError, match="read-only"):
        DataField("x", type="formula", formula="1").clean(1)
    with pytest.raises(ValueError, match="read-only"):
        DataField("x", editable=False).clean("a")


def test_rollup_functions():
    nums = [3, 5, None, 4]
    assert rollup("count", nums) == 3
    assert rollup("sum", nums) == 12
    assert rollup("avg", nums) == 4
    assert rollup("min", nums) == 3
    assert rollup("max", nums) == 5
    assert rollup("list", ["a", None, "b"]) == "a, b"
    assert rollup("sum", []) is None
    assert rollup("sum", ["a", 1]) == ERR


def test_rollup_over_a_relation_of_the_same_row():
    fields = (
        DataField("title"),
        DataField("team", type="relation", to=PEOPLE, many=True),
        DataField("roles", type="rollup", relation="team", field="role", fn="list"),
        DataField("size", type="rollup", relation="team", fn="count"),
    )
    rows = ({"id": 1, "title": "x", "team": ("a", "b")}, {"id": 2, "title": "y", "team": ()})
    assert [r.values["roles"] for r in records(rows, fields)] == ["Dev, Ops", ""]
    assert [r.values["size"] for r in records(rows, fields)] == [2, 0]


def test_rollup_over_the_rows_that_point_here():
    tasks = make_rows()
    fields = (
        DataField("name"),
        DataField("n", type="rollup", reverse=(tasks, "project"), fn="count"),
        DataField("hours", type="rollup", reverse=(tasks, "project"), field="hours", fn="sum"),
        DataField("avg", type="rollup", reverse=(tasks, "project"), field="hours", fn="avg"),
    )
    got = {r.key: r.values for r in records(PROJECTS, fields)}
    assert (got[1]["n"], got[1]["hours"], got[1]["avg"]) == (2, 8, 4)
    assert (got[2]["n"], got[2]["hours"]) == (1, None)  # the only row has no hours


def test_rollup_needs_a_relation_field():
    with pytest.raises(ValueError, match="relation"):
        records([{"id": 1}], (DataField("a", type="rollup", relation="b", fn="count"), DataField("b")))
    with pytest.raises(ValueError, match="relation= or reverse="):
        DataField("a", type="rollup", fn="sum", field="x")  # no relation and no reverse
    with pytest.raises(ValueError, match="fn in"):
        DataField("a", type="rollup", relation="b", fn="median", field="x")


def test_formula_as_text_and_as_function():
    fields = (
        DataField("price", type="money"),
        DataField("qty", type="number"),
        DataField("total", type="formula", formula="price * qty"),
        DataField("big", type="formula", formula=lambda row: row["total"] > 10),
        DataField("ratio", type="formula", formula="price / qty"),
        DataField("twice", type="formula", formula="total * 2"),
        DataField("bad", type="formula", formula="price *"),
    )
    rows = ({"id": 1, "price": 2.5, "qty": 5}, {"id": 2, "price": 1, "qty": 0}, {"id": 3, "price": 4})
    got = [r.values for r in records(rows, fields)]
    assert [(v["total"], v["big"], v["twice"]) for v in got] == [(12.5, True, 25.0), (0, False, 0), (0, False, 0)]
    assert [v["ratio"] for v in got] == [0.5, ERR, ERR]  # an empty number counts as 0
    assert {v["bad"] for v in got} == {ERR}


def test_formulas_using_each_other_in_a_circle_give_an_error_value():
    fields = (
        DataField("n", type="number"),
        DataField("a", type="formula", formula="b + 1"),
        DataField("b", type="formula", formula="a + 1"),
        DataField("c", type="formula", formula="a + n"),
        DataField("s", type="formula", formula="s + 1"),
        DataField("ok", type="formula", formula="n + 1"),
    )
    (row,) = (r.values for r in records([{"id": 1, "n": 1}], fields))
    assert (row["a"], row["b"], row["c"], row["s"]) == (CYCLE, CYCLE, CYCLE, CYCLE)
    assert row["ok"] == 2


def test_formula_may_use_a_rollup_and_another_formula_in_any_order():
    fields = (
        DataField("team", type="relation", to=PEOPLE, many=True),
        DataField("size", type="rollup", relation="team", fn="count"),
        DataField("double", type="formula", formula="half * 4"),  # uses a formula that comes after it
        DataField("half", type="formula", formula="size / 2"),
    )
    (row,) = (r.values for r in records([{"id": 1, "team": ("a", "b")}], fields))
    assert (row["size"], row["half"], row["double"]) == (2, 1.0, 4.0)


def test_rows_need_unique_keys_and_fields_unique_names():
    with pytest.raises(ValueError, match="unique"):
        records([{"id": 1}, {"id": 1}], (DataField("a"),))
    with pytest.raises(ValueError, match="`id`"):
        records([{"title": "x"}], (DataField("title"),))
    with pytest.raises(ValueError, match="unique"):
        records([], (DataField("a"), DataField("a")))
    with pytest.raises(ValueError, match="Python name"):
        DataField("two words")


def test_row_change_apply_writes_every_cell_without_touching_the_original():
    rows = make_rows()
    change = RowChange(1, "title", "New", (RowChange(3, "hours", 9),))
    out = change.apply(rows)
    assert (out[0]["title"], out[2]["hours"], out[1]["title"]) == ("New", 9, "Fix bug")
    assert rows[0]["title"] == "Write"


# ---------------------------------------------------------------- the component


class Tasks(State):
    rows: tuple[dict, ...] = make_rows()
    view: str = "table"
    query: DataQuery = DataQuery()
    opened: object = None
    changes: int = 0
    day: object = None

    def change(self, change: RowChange) -> None:
        self.rows = change.apply(self.rows)
        self.changes += 1

    def open(self, key: int) -> None:
        self.opened = key

    def create(self, day: date) -> None:
        self.day = day


def tasks_view(s: Tasks):
    yield DataView(
        s.rows,
        FIELDS,
        views=VIEWS,
        view=Tasks.view,
        query=Tasks.query,
        on_change=Tasks.change,
        on_open=Tasks.open,
        on_create=Tasks.create,
        key="dv",
    )


def make_tester() -> Tester:
    return Tester(App(Tasks(), tasks_view))


def shown_ids(t: Tester) -> list:
    """The row keys drawn by the current view, whatever the view is."""
    view = t.state.view
    if view == "table":
        return [r["id"] for r in t.find("dv-table").props["rows"]]
    if view == "board":
        return [int(c["id"]) for col in t.find("dv-board").props["columns"] for c in col["cards"]]
    if view == "gallery":
        return [int(i["id"]) for i in t.find("dv-gallery").props["items"]]
    if view == "calendar":
        return [int(e["id"]) for e in t.find("dv-calendar").props["events"]]
    return [int(str(n.key).removeprefix("row-")) for n in iter_nodes(t.tree) if str(n.key).startswith("row-")]


def test_every_view_draws_the_same_filtered_rows():
    t = make_tester()
    t.send("dv-search", "change", "To do")
    kept = sorted(keys(run(make_rows(), t.state.query)))
    assert kept == [1, 3]
    for view in ("table", "board", "list", "gallery"):
        t.send("dv-views", "change", view)
        assert sorted(shown_ids(t)) == kept, view
    t.send("dv-views", "change", "calendar")  # the calendar draws only rows with a date
    assert shown_ids(t) == [1]


def test_toolbar_writes_search_filter_sort_and_group_to_the_query():
    t = make_tester()
    t.send("dv-search", "change", "fix")
    t.send("dv-sort", "change", "hours")
    t.send("dv-desc", "click")
    assert (t.state.query.search, t.state.query.sort, t.state.query.desc) == ("fix", "hours", True)
    t.send("dv-filter-status", "change", "Done")
    assert t.state.query.filters == (DataFilter("status", "eq", "Done"),)
    assert shown_ids(t) == [2]
    t.send("dv-filter-status", "change", "")
    assert t.state.query.filters == ()
    t.send("dv-filter-done", "change", "no")
    t.send("dv-filter-title", "change", "ri")
    t.send("dv-filter-due", "change", ["2026-05-01", "2026-05-05"])
    assert {f.field for f in t.state.query.filters} == {"done", "title", "due"}
    t.send("dv-clear", "click")
    assert t.state.query.filters == ()
    t.send("dv-search", "change", "")
    t.send("dv-views", "change", "board")
    t.send("dv-group", "change", "project")
    assert t.state.query.group == "project"
    assert [c["title"] for c in t.find("dv-board").props["columns"]] == ["Alpha", "Beta", "No project"]


@pytest.mark.parametrize(
    ("node", "event", "bad"),
    [
        ("dv-search", "change", 5),
        ("dv-search", "change", "x" * 500),
        ("dv-sort", "change", "nope"),
        ("dv-sort", "change", ["title"]),
        ("dv-filter-status", "change", "Nope"),
        ("dv-filter-status", "change", True),
        ("dv-filter-done", "change", "maybe"),
        ("dv-filter-due", "change", ["not a date", ""]),
        ("dv-filter-due", "change", "2026-05-01"),
        ("dv-views", "change", "kanban"),
        ("dv-views", "change", 3),
    ],
)
def test_bad_toolbar_values_are_refused(node, event, bad):
    t = make_tester()
    t.send(node, event, bad)
    assert t.state.query == DataQuery()
    assert t.state.view == "table"


def test_group_control_refuses_a_field_that_cannot_group():
    t = make_tester()
    t.send("dv-views", "change", "list")
    t.send("dv-group", "change", "hours")
    t.send("dv-group", "change", "title")
    assert t.state.query.group == ""
    t.send("dv-group", "change", "status")
    assert t.state.query.group == "status"


def test_table_edit_reaches_on_change_converted_and_validated():
    t = make_tester()
    t.send("dv-table", "edit", [[1, "title", "Renamed"], [1, "hours", 7], [3, "project", "Alpha"]])
    assert t.state.changes == 1
    assert [(r["title"], r["hours"]) for r in t.state.rows[:1]] == [("Renamed", 7)]
    assert t.state.rows[2]["project"] == 1  # the grid sends the label, the row stores the key
    t.send("dv-table", "edit", [[2, "status", "Nope"]])  # not an option
    t.send("dv-table", "edit", [[9, "title", "x"]])  # no such row
    t.send("dv-table", "edit", [[1, "project", "Gamma"]])  # no such relation row
    assert t.state.changes == 1


def test_computed_columns_cannot_be_edited_from_the_table():
    class S(State):
        rows: tuple[dict, ...] = ({"id": 1, "a": 2},)
        hit: int = 0

        def change(self, change: RowChange) -> None:
            self.hit += 1

    fields = (DataField("a", type="number"), DataField("double", type="formula", formula="a * 2"))
    t = Tester(App(S(), lambda s: DataView(s.rows, fields, on_change=S.change, key="dv")))
    t.send("dv-table", "edit", [[1, "double", "7"]])
    assert t.state.hit == 0
    assert t.find("dv-table").props["rows"][0]["v"]["double"] == "4"


def test_dragging_a_card_changes_the_group_field_and_bad_moves_are_refused():
    t = make_tester()
    t.send("dv-views", "change", "board")
    t.send("dv-board", "move", ["1", "Done", 0])
    assert t.state.rows[0]["status"] == "Done"
    t.send("dv-board", "move", ["1", "Nope", 0])
    t.send("dv-board", "move", ["99", "Done", 0])
    t.send("dv-board", "move", ["1", "Done", 99])
    assert (t.state.changes, t.state.rows[0]["status"]) == (1, "Done")


def test_board_columns_by_a_relation_move_cards_between_linked_rows():
    t = make_tester()
    t.send("dv-views", "change", "list")
    t.send("dv-group", "change", "project")
    t.send("dv-views", "change", "board")
    t.send("dv-board", "move", ["4", "2", 0])
    assert t.state.rows[3]["project"] == 2
    t.send("dv-board", "move", ["4", "", 0])  # the column of rows with no project
    assert t.state.rows[3]["project"] is None


def test_open_sends_the_row_key_from_every_view():
    t = make_tester()
    t.send("dv-table", "open", 2)
    assert t.state.opened == 2
    t.send("dv-views", "change", "board")
    t.send("dv-board", "open", "3")
    assert t.state.opened == 3
    t.send("dv-views", "change", "gallery")
    t.send("dv-gallery", "open", "4")
    assert t.state.opened == 4
    t.send("dv-views", "change", "list")
    t.click("row-1")
    assert t.state.opened == 1
    t.send("dv-views", "change", "calendar")
    t.send("dv-calendar", "open", "2")
    assert t.state.opened == 2
    t.send("dv-calendar", "create", "2026-06-01")
    assert t.state.day == date(2026, 6, 1)
    for node, name, bad in (("dv-calendar", "open", "99"), ("dv-calendar", "create", "x")):
        t.send(node, name, bad)
    assert t.state.opened == 2
    assert t.state.day == date(2026, 6, 1)


def test_calendar_move_writes_the_date_field_and_refuses_bad_ids_and_dates():
    t = make_tester()
    t.send("dv-views", "change", "calendar")
    t.send("dv-calendar", "move", ["1", "2026-05-20"])
    assert t.state.rows[0]["due"] == date(2026, 5, 20)
    for bad in (["99", "2026-05-20"], ["1", "2026-13-40"], ["1", "yesterday"], ["1", 5], ["1"], "1", None):
        t.send("dv-calendar", "move", bad)
    assert t.state.changes == 1
    assert t.state.rows[0]["due"] == date(2026, 5, 20)


def test_gallery_cover_is_checked_like_an_image_and_hidden_fields_stay_out():
    fields = (DataField("title"), DataField("cover", hidden=True), DataField("note"))
    rows = (
        {"id": 1, "title": "a", "cover": "https://example.com/a.png", "note": "n"},
        {"id": 2, "title": "b", "cover": "http://127.0.0.1/x.png", "note": ""},
        {"id": 3, "title": "c", "cover": "javascript:alert(1)", "note": ""},
    )
    view = (ViewSpec("gallery", cover="cover"), ViewSpec("table"))
    t = Tester(App(State(), lambda s: DataView(rows, fields, views=view, view="gallery", key="dv")))
    items = t.find("dv-gallery").props["items"]
    assert [i["cover"] for i in items] == ["https://example.com/a.png", "", ""]
    assert items[0]["fields"] == [["Note", "n"]]


def test_views_without_what_they_need_are_refused():
    for spec in (ViewSpec("board"), ViewSpec("board", group_by="title"), ViewSpec("calendar", date="title")):
        with pytest.raises(ValueError, match=r"view|board|calendar"):
            spec.check(BY_NAME)
    kind: Any = "map"
    with pytest.raises(ValueError, match="unknown view"):
        ViewSpec(kind)
    with pytest.raises(ValueError, match="at most one"):
        DataView(make_rows(), FIELDS, views=(ViewSpec("table"), ViewSpec("table")))


def test_without_on_change_nothing_is_editable_and_without_a_query_there_is_no_toolbar():
    t = Tester(App(State(), lambda s: DataView(make_rows(), FIELDS, key="dv")))
    assert t.find("dv-table").props.get("editable") is None
    assert "edit" not in t.find("dv-table").events
    with pytest.raises(LookupError):
        t.find("dv-search")
