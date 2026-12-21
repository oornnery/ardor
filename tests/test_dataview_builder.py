"""The filter builder of a DataView: rows, nested groups, and what it refuses."""

from datetime import date

import pytest
from dataview_data import FIELDS, ROWS

from ardor import App, DataFilter, DataQuery, DataView, FilterGroup, State
from ardor.components.dataview_query import MAX_FILTER_DEPTH, MAX_FILTERS
from ardor.testing import Tester


class Db(State):
    query: DataQuery = DataQuery()


def make(query: DataQuery | None = None) -> Tester:
    def page(s: Db):
        yield DataView(ROWS, FIELDS, query=Db.query, key="dv")

    return Tester(App(Db(query=query or DataQuery()), page))


def row(t: Tester, at: str = "0") -> DataFilter:
    node = t.state.query.filters[int(at)]
    assert isinstance(node, DataFilter)
    return node


def test_a_new_row_starts_with_a_condition_that_filters_nothing_and_can_be_changed_step_by_step():
    t = make()
    t.send("dv-g-root-add", "click")
    assert row(t) == DataFilter("title", "contains", None)
    t.send("dv-f-0-value", "change", "re")
    t.send("dv-f-0-op", "change", "starts")
    assert row(t) == DataFilter("title", "starts", "re")
    t.send("dv-f-0-field", "change", "hours")  # another kind: a fresh condition
    assert row(t) == DataFilter("hours", "eq", None)
    t.send("dv-f-0-op", "change", "range")
    t.send("dv-f-0-low", "change", "2")
    t.send("dv-f-0-high", "change", "5.5")
    assert row(t) == DataFilter("hours", "range", (2, 5.5))


def test_changing_the_field_keeps_the_condition_when_the_new_field_filters_the_same_way():
    t = make(DataQuery(filters=(DataFilter("title", "ends", "x"),)))
    t.send("dv-f-0-field", "change", "status")
    assert row(t) == DataFilter("status", "any_of", ())
    t.send("dv-f-0-field", "change", "title")
    t.send("dv-f-0-op", "change", "ends")
    t.send("dv-f-0-value", "change", "x")
    t.send("dv-f-0-field", "change", "cost")  # a number field: another way
    assert row(t).op == "eq"


@pytest.mark.parametrize(
    ("field", "op", "key", "raw", "value"),
    [
        ("due", "eq", "value", "2026-05-06", date(2026, 5, 6)),
        ("due", "range", "value", ["2026-05-01", ""], (date(2026, 5, 1), None)),
        ("due", "last_days", "value", "7", 7),
        ("hours", "ge", "value", "4", 4),
        ("hours", "lt", "value", "", None),
        ("status", "any_of", "value", ["Done", "Doing"], ("Done", "Doing")),
        ("tags", "none_of", "value", ["Bug"], ("Bug",)),
        ("project", "contains", "value", 2, 2),
        ("project", "contains", "value", "", None),
    ],
)
def test_every_kind_of_value_control_writes_a_value_of_the_right_type(field, op, key, raw, value):
    t = make(DataQuery(filters=(DataFilter(field, op, None if op != "range" else (None, None)),)))
    t.send(f"dv-f-0-{key}", "change", raw)
    assert row(t) == DataFilter(field, op, value)


def test_conditions_with_no_value_have_no_value_control_and_keep_the_value_when_the_shape_is_the_same():
    t = make(DataQuery(filters=(DataFilter("due", "today"),)))
    with pytest.raises(LookupError):
        t.find("dv-f-0-value")
    t.send("dv-f-0-op", "change", "eq")
    t.send("dv-f-0-value", "change", "2026-05-06")
    t.send("dv-f-0-op", "change", "lt")  # same shape: a day
    assert row(t) == DataFilter("due", "lt", date(2026, 5, 6))
    t.send("dv-f-0-op", "change", "range")  # another shape: starts empty
    assert row(t) == DataFilter("due", "range", (None, None))


def test_groups_nest_and_each_one_has_its_own_and_or_switch():
    t = make()
    t.send("dv-g-root-add", "click")
    t.send("dv-g-root-nest", "click")
    t.send("dv-g-1-mode", "change", "or")
    t.send("dv-f-1-0-field", "change", "hours")
    t.send("dv-f-1-0-op", "change", "gt")
    t.send("dv-f-1-0-value", "change", "4")
    t.send("dv-g-1-add", "click")
    t.send("dv-g-1-nest", "click")
    t.send("dv-g-1-2-mode", "change", "or")
    assert t.state.query.filters[1] == FilterGroup(
        (
            DataFilter("hours", "gt", 4),
            DataFilter("title", "contains", None),
            FilterGroup((DataFilter("title", "contains", None),), "or"),
        ),
        "or",
    )
    assert t.state.query.match == "and"
    t.send("dv-g-root-mode", "change", "or")
    assert t.state.query.match == "or"


def test_a_row_and_a_group_can_be_removed_and_clear_empties_everything():
    t = make()
    t.send("dv-g-root-add", "click")
    t.send("dv-g-root-nest", "click")
    t.send("dv-f-1-0-remove", "click")
    assert t.state.query.filters[1] == FilterGroup(())
    t.send("dv-g-1-remove", "click")
    t.send("dv-f-0-remove", "click")
    assert t.state.query.filters == ()
    t.send("dv-g-root-add", "click")
    t.send("dv-g-root-mode", "change", "or")
    t.send("dv-clear", "click")
    assert t.state.query == DataQuery()


def test_the_trigger_counts_the_conditions_in_every_group():
    t = make(DataQuery(filters=(DataFilter("done", "checked"), FilterGroup((DataFilter("hours", "gt", 1),)))))
    assert t.find("dv-filter").props["trigger_text"] == "Filter · 2"


@pytest.mark.parametrize(
    ("key", "bad"),
    [
        ("dv-f-0-field", "nope"),
        ("dv-f-0-field", 3),
        ("dv-f-0-field", ["title"]),
        ("dv-f-0-op", "lt"),  # a number condition on a text field
        ("dv-f-0-op", "today"),
        ("dv-f-0-op", "nope"),
        ("dv-f-0-op", None),
        ("dv-f-0-value", 5),
        ("dv-f-0-value", ["a"]),
        ("dv-g-root-mode", "xor"),
        ("dv-g-root-mode", True),
    ],
)
def test_an_unknown_field_a_condition_the_field_cannot_take_and_a_wrong_value_are_refused(key, bad):
    start = DataQuery(filters=(DataFilter("title", "contains", "a"),))
    t = make(start)
    t.send(key, "change", bad)
    assert t.state.query == start


@pytest.mark.parametrize(
    ("field", "op", "raw"),
    [
        ("hours", "eq", "five"),
        ("hours", "eq", "nan"),
        ("hours", "eq", "inf"),
        ("hours", "range", ["1", "2"]),
        ("due", "eq", "yesterday"),
        ("due", "eq", "2026-13-45"),
        ("due", "range", ["2026-05-01"]),
        ("due", "last_days", "0"),
        ("due", "last_days", "99999"),
        ("status", "any_of", ["Nope"]),
        ("status", "any_of", ["Done", "Done"]),
        ("status", "any_of", "Done"),
        ("project", "contains", 99),
    ],
)
def test_a_value_the_condition_cannot_take_is_refused(field, op, raw):
    start = DataQuery(filters=(DataFilter(field, op, (None, None) if op == "range" else None),))
    t = make(start)
    node = "dv-f-0-low" if op == "range" and field == "hours" else "dv-f-0-value"
    t.send(node, "change", raw)
    assert t.state.query == start


def _deep() -> DataQuery:
    group = FilterGroup((DataFilter("title", "contains", "a"),))
    for _ in range(MAX_FILTER_DEPTH - 2):
        group = FilterGroup((group,))
    return DataQuery(filters=(group,))


def test_groups_stop_at_the_depth_limit():
    t = make(_deep())
    path = "-".join(["0"] * (MAX_FILTER_DEPTH - 1))
    assert t.find(f"dv-g-{path}-nest").props["disabled"] is True
    with pytest.raises(LookupError):
        t.send(f"dv-g-{path}-nest", "click")
    assert t.find(f"dv-g-{path}-add").props.get("disabled") is None  # a filter still fits there


def test_the_query_stops_at_the_limit_of_filters():
    full = DataQuery(filters=tuple(DataFilter("title", "contains", str(i)) for i in range(MAX_FILTERS)))
    t = make(full)
    assert t.find("dv-g-root-add").props["disabled"] is True
    with pytest.raises(LookupError):
        t.send("dv-g-root-add", "click")


def test_a_filter_on_a_hidden_field_is_kept_and_shown_but_cannot_be_picked_again():
    from ardor import DataField

    fields = (DataField("title"), DataField("cover", hidden=True))

    def page(s: Db):
        yield DataView(({"id": 1, "title": "x", "cover": "u"},), fields, query=Db.query, key="dv")

    t = Tester(App(Db(query=DataQuery(filters=(DataFilter("cover", "contains", "u"),))), page))
    names = [o[0] if isinstance(o, (list, tuple)) else o["value"] for o in t.find("dv-f-0-field").props["options"]]
    assert "cover" in names
    t.send("dv-f-0-field", "change", "title")
    t.send("dv-f-0-field", "change", "cover")
    assert row(t).field == "title"
