"""DataView chart view and `aggregate_records`: totals by category, date buckets, series, pick to filter, chips."""

from datetime import date, timedelta
from typing import Any

import pytest

from ardor import (
    App,
    DataField,
    DataFilter,
    DataQuery,
    DataView,
    EventCalendar,
    Gantt,
    State,
    ViewSpec,
    aggregate_records,
    read_records,
)
from ardor.l10n import L10n, using
from ardor.testing import Tester
from ardor.tree import iter_nodes

PROJECTS = ({"id": 1, "name": "Alpha"}, {"id": 2, "name": "Beta"})
FIELDS = (
    DataField("title"),
    DataField("status", type="select", options=("To do", "Doing", "Done")),
    DataField("owner", type="select", options=("Ann", "Ben")),
    DataField("due", type="date"),
    DataField("hours", type="number"),
    DataField("project", type="relation", to=PROJECTS),
    DataField("done", type="checkbox"),
)
ROWS = (
    {"id": 1, "title": "a", "status": "To do", "owner": "Ann", "due": date(2026, 1, 5), "hours": 3, "project": 1},
    {"id": 2, "title": "b", "status": "Done", "owner": "Ben", "due": date(2026, 1, 20), "hours": 5, "project": 1},
    {"id": 3, "title": "c", "status": "To do", "owner": "Ben", "due": date(2026, 3, 2), "hours": None, "project": 2},
    {"id": 4, "title": "d", "status": "To do", "owner": "Ann", "due": None, "hours": 4, "project": None},
)
RECS = read_records(ROWS, FIELDS)


def totals(**kw) -> dict:
    agg = aggregate_records(RECS, FIELDS, **kw)
    return {c.label: row for c, row in zip(agg.series, agg.values, strict=True)}


def test_sum_by_a_select_keeps_the_option_order_and_adds_each_group():
    agg = aggregate_records(RECS, FIELDS, "status", "hours", "sum")
    assert [(c.key, v) for c, v in zip(agg.x, agg.values[0], strict=True)] == [("To do", 7.0), ("Done", 5.0)]


@pytest.mark.parametrize(("agg", "expected"), [("sum", 7.0), ("avg", 3.5), ("min", 3.0), ("max", 4.0), ("count", 2.0)])
def test_each_aggregate_reads_only_the_numbers_of_the_group(agg, expected):
    assert aggregate_records(RECS, FIELDS, "status", "hours", agg).values[0][0] == expected


def test_count_rows_ignores_the_aggregate_and_counts_the_empty_ones_too():
    agg = aggregate_records(RECS, FIELDS, "status", "count", "sum")
    assert agg.values == ((3.0, 1.0),)


def test_dates_group_by_month_with_the_months_between_and_a_group_for_no_date():
    agg = aggregate_records(RECS, FIELDS, "due", "hours", "sum")
    assert [c.key for c in agg.x] == [date(2026, 1, 1), date(2026, 2, 1), date(2026, 3, 1), None]
    assert agg.values == ((8.0, 0.0, 0.0, 4.0),)
    weeks = aggregate_records(RECS, FIELDS, "due", "count", "sum", bucket="week")
    assert weeks.x[0].key == date(2026, 1, 5)
    years = aggregate_records(RECS, FIELDS, "due", "count", "sum", bucket="year")
    assert [c.key for c in years.x] == [date(2026, 1, 1), None]
    assert years.x[0].label == "2026"


def test_a_series_splits_the_groups():
    got = totals(x="status", y="hours", agg="sum", series="owner")
    assert got["Ann"] == (7.0, 0.0)
    assert got["Ben"] == (0.0, 5.0)


def test_a_relation_groups_by_the_row_title_and_empty_is_last():
    agg = aggregate_records(RECS, FIELDS, "project", "count", "sum")
    assert [c.label for c in agg.x] == ["Alpha", "Beta", "Empty"]


def test_bad_names_and_options_raise():
    for kw in ({"x": "nope"}, {"y": "title"}, {"agg": "median"}, {"bucket": "decade"}, {"series": "nope"}):
        args: dict[str, Any] = {"x": "status", "y": "hours", "agg": "sum", **kw}
        with pytest.raises(ValueError, match="aggregate"):
            aggregate_records(RECS, FIELDS, **args)


class Board(State):
    rows: tuple[dict, ...] = ROWS
    query: DataQuery = DataQuery()
    spec: ViewSpec = ViewSpec("chart", chart="bar", x="status", y="hours", agg="sum")

    def keep(self, spec: ViewSpec) -> None:
        self.spec = spec


def make(spec: ViewSpec | None = None) -> Tester:
    def view(s: Board):
        yield DataView(
            s.rows, FIELDS, views=[spec or s.spec], query=Board.query, on_views=Board.keep, key="dv", label="Chart"
        )

    return Tester(App(Board(), view))


def test_the_chart_draws_the_shown_rows_only():
    t = make()
    t.send("dv-search", "change", "Ann")
    svg = t.find("dv-chart").props["svg"]
    assert "To do" in svg
    assert "Done" not in svg


def test_picking_a_mark_adds_a_filter_and_a_chip_removes_it():
    t = make()
    t.send("dv-chart", "pick", ["", 1])  # the second category: Done
    assert t.state.query.filters == (DataFilter("status", "any_of", ("Done",)),)
    t.click("dv-chip-status")
    assert t.state.query.filters == ()


def test_picking_with_a_series_filters_both_and_a_date_bucket_filters_its_days():
    spec = ViewSpec("chart", chart="bar", x="due", y="count", series="owner")
    t = make(spec)
    t.send("dv-chart", "pick", ["Ben", 2])  # March, Ben
    assert t.state.query.filters == (
        DataFilter("due", "range", (date(2026, 3, 1), date(2026, 3, 31))),
        DataFilter("owner", "any_of", ("Ben",)),
    )


def test_a_pick_that_is_not_a_mark_is_refused_and_a_pie_ignores_the_series():
    t = make()
    for bad in (["", 9], ["x", 0], "x", None):
        t.send("dv-chart", "pick", bad)
    assert t.state.query.filters == ()
    pie = make(ViewSpec("chart", chart="pie", x="status", series="owner"))
    pie.send("dv-chart", "pick", ["", 0])
    assert pie.state.query.filters == (DataFilter("status", "any_of", ("To do",)),)


def test_the_settings_popover_saves_through_on_views_and_refuses_unknown_values():
    t = make()
    t.send("dv-chart-chart", "change", "line")
    t.send("dv-chart-x", "change", "owner")
    t.send("dv-chart-agg", "change", "avg")
    assert (t.state.spec.chart, t.state.spec.x, t.state.spec.agg) == ("line", "owner", "avg")
    for node, bad in (("dv-chart-chart", "radar"), ("dv-chart-x", "nope"), ("dv-chart-y", "title")):
        t.send(node, "change", bad)
    assert t.state.spec.chart == "line"
    assert t.state.spec.y == "hours"


def test_the_chart_view_checks_its_spec():
    for spec in (ViewSpec("chart"), ViewSpec("chart", x="title", y="status"), ViewSpec("chart", x="nope")):
        with pytest.raises(ValueError, match=r"chart|field"):
            DataView(ROWS, FIELDS, views=[spec])
    with pytest.raises(ValueError, match="chart"):
        ViewSpec("chart", chart="radar", x="status")


def test_the_chart_writes_money_as_money_and_a_count_as_a_number():
    fields = tuple(DataField("hours", type="money") if f.name == "hours" else f for f in FIELDS)

    def svg(y: str) -> str:
        spec = ViewSpec("chart", chart="bar", x="status", y=y, agg="sum")
        with using(L10n.build("en")):
            node = DataView(ROWS, fields, views=[spec], key="dv")
        return next(n for n in iter_nodes(node) if n.key == "dv-chart").props["svg"]

    assert "$7.00" in svg("hours")
    assert "$" not in svg("count")


@pytest.mark.parametrize(
    ("locale", "given", "first", "first_day"),
    [("en-US", None, date(2026, 1, 4), 0), ("en-GB", None, date(2026, 1, 5), 1), ("en-GB", 5, date(2026, 1, 3), 6)],
)
def test_the_week_begins_where_the_locale_or_week_start_says(locale, given, first, first_day):
    def shown(spec: ViewSpec) -> Tester:
        def view(s: Board):
            yield DataView(ROWS, FIELDS, views=[spec], query=Board.query, week_start=given, key="dv")

        return Tester(App(Board(), view, locale=locale))

    for spec in (ViewSpec("timeline", start="due"), ViewSpec("calendar", date="due")):
        (node,) = [n for n in iter_nodes(shown(spec).tree) if isinstance(n, (Gantt, EventCalendar))]
        assert node.props.get("first_day", 0) == first_day  # the calendar leaves its default out
    t = shown(ViewSpec("chart", chart="bar", x="due", y="count", bucket="week"))
    t.send("dv-chart", "pick", ["", 0])  # the week of 5 January
    assert t.state.query.filters == (DataFilter("due", "range", (first, first + timedelta(days=6))),)
