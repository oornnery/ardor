"""DataView timeline: rows as Gantt bars, drag writes the date fields, rows without a start wait unscheduled."""

from datetime import date

import pytest

from ardor import App, DataField, DataQuery, DataView, RowChange, State, ViewSpec
from ardor.testing import Tester
from ardor.tree import iter_nodes

FIELDS = (
    DataField("title"),
    DataField("status", type="select", options=("To do", "Doing", "Done")),
    DataField("start", type="date"),
    DataField("end", type="date"),
)
ROWS = (
    {"id": 1, "title": "Write", "status": "To do", "start": date(2026, 5, 4), "end": date(2026, 5, 8)},
    {"id": 2, "title": "Fix", "status": "Done", "start": date(2026, 5, 6), "end": None},
    {"id": 3, "title": "Ship", "status": "To do", "start": None, "end": None},
)


class Plan(State):
    rows: tuple[dict, ...] = ROWS
    query: DataQuery = DataQuery()
    spec: ViewSpec = ViewSpec("timeline", start="start", end="end")
    opened: int = 0

    def change(self, change: RowChange) -> None:
        self.rows = change.apply(self.rows)

    def open(self, key: int) -> None:
        self.opened = key

    def keep(self, spec: ViewSpec) -> None:
        self.spec = spec


def make(spec: ViewSpec | None = None, *, edit: bool = True, fields=FIELDS) -> Tester:
    def view(s: Plan):
        yield DataView(
            s.rows,
            fields,
            views=[spec or s.spec],
            query=Plan.query,
            on_change=Plan.change if edit else None,
            on_open=Plan.open,
            on_views=Plan.keep,
            key="dv",
        )

    return Tester(App(Plan(), view))


def test_rows_with_a_start_become_bars_and_the_rest_are_unscheduled():
    t = make()
    tasks = t.find("dv-timeline").props["tasks"]
    assert [(x["id"], x["start"], x["end"]) for x in tasks] == [
        ("1", "2026-05-04", "2026-05-08"),
        ("2", "2026-05-06", "2026-05-06"),  # no end: a one day bar
    ]
    assert t.find("dv-unsched-list").children[0].key == "row-3"


def test_the_query_group_makes_one_lane_group_per_value():
    t = make()
    t.send("dv-group", "change", "status")
    tasks = t.find("dv-timeline").props["tasks"]
    assert [(x["id"], x["group"]) for x in tasks] == [("1", "To do"), ("2", "Done")]


def test_drag_writes_start_and_end_and_a_one_field_timeline_writes_only_start():
    t = make()
    t.send("dv-timeline", "change", ["1", "2026-05-11", "2026-05-15"])
    assert (t.state.rows[0]["start"], t.state.rows[0]["end"]) == (date(2026, 5, 11), date(2026, 5, 15))
    alone = make(ViewSpec("timeline", start="start"))
    alone.send("dv-timeline", "change", ["2", "2026-05-20", "2026-05-20"])
    assert alone.state.rows[1]["start"] == date(2026, 5, 20)
    assert alone.state.rows[1]["end"] is None


def test_a_bad_drag_or_open_is_refused_and_a_valid_open_gets_the_row_key():
    t = make()
    for bad in (["9", "2026-05-11", "2026-05-15"], ["1", "2026-05-15", "2026-05-11"], ["1", "x", "y"], "1", None):
        t.send("dv-timeline", "change", bad)
    t.send("dv-timeline", "open", "99")
    assert t.state.rows == ROWS
    assert t.state.opened == 0
    t.send("dv-timeline", "open", "2")
    assert t.state.opened == 2


def test_read_only_date_fields_make_a_read_only_timeline():
    fields = (*FIELDS[:2], DataField("start", type="date", editable=False), FIELDS[3])
    t = make(fields=fields)
    assert "editable" not in t.find("dv-timeline").props
    assert "change" not in t.find("dv-timeline").events


def test_the_scale_control_saves_through_on_views():
    t = make()
    t.send("dv-scale", "change", "month")
    assert t.state.spec.scale == "month"
    t.send("dv-scale", "change", "year")
    assert t.state.spec.scale == "month"


def test_filtered_out_rows_leave_the_timeline_and_the_unscheduled_list():
    t = make()
    t.send("dv-search", "change", "Fix")
    assert [x["id"] for x in t.find("dv-timeline").props["tasks"]] == ["2"]
    assert not [n for n in iter_nodes(t.tree) if n.key == "row-3"]


def test_the_timeline_needs_a_date_start_field():
    for spec in (
        ViewSpec("timeline"),
        ViewSpec("timeline", start="title"),
        ViewSpec("timeline", start="start", end="title"),
    ):
        with pytest.raises(ValueError, match="timeline"):
            DataView(ROWS, FIELDS, views=[spec])
    with pytest.raises(ValueError, match="scale"):
        ViewSpec("timeline", start="start", scale="year")
