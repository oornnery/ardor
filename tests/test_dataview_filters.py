"""DataView filters: conditions per field kind, AND/OR groups, relative dates, limits, JSON and the builder."""

from datetime import date
from typing import Any

import pytest
from dataview_data import BY_NAME, FIELDS, ROWS, run

from ardor import DataFilter, DataQuery, FilterGroup
from ardor.components.dataview_filter_tree import filters_from_wire, filters_to_wire
from ardor.components.dataview_query import MAX_FILTER_DEPTH, MAX_FILTERS, check_query


def only(*filters: DataFilter, **query) -> list:
    return run(DataQuery(filters=filters, **query))


# ---------------------------------------------------------------- text


def test_text_conditions_ignore_case_and_match_whole_text_or_parts():
    assert only(DataFilter("title", "eq", "ship IT")) == [3]
    assert only(DataFilter("title", "ne", "ship it")) == [1, 2, 4, 5, 6]
    assert only(DataFilter("title", "contains", "RE")) == [5, 6]
    assert only(DataFilter("title", "not_contains", "e")) == [2, 3, 4]
    assert only(DataFilter("title", "starts", "re")) == [5, 6]
    assert only(DataFilter("title", "ends", "bug")) == [2]


def test_empty_and_not_empty_work_on_every_kind():
    assert only(DataFilter("status", "empty")) == [6]
    assert only(DataFilter("tags", "empty")) == [3, 5, 6]
    assert only(DataFilter("due", "not_empty")) == [1, 2, 3, 4, 5]
    assert only(DataFilter("project", "empty")) == [4]
    assert only(DataFilter("hours", "empty")) == [3]  # zero is a number, not empty


# ---------------------------------------------------------------- numbers (also a formula with a format)


def test_number_conditions_compare_as_numbers():
    assert only(DataFilter("hours", "eq", 5)) == [2]
    assert only(DataFilter("hours", "ne", 5)) == [1, 3, 4, 5, 6]
    assert only(DataFilter("hours", "lt", 3)) == [4, 6]
    assert only(DataFilter("hours", "le", 3)) == [1, 4, 6]
    assert only(DataFilter("hours", "gt", 5)) == [5]
    assert only(DataFilter("hours", "ge", 5)) == [2, 5]
    assert only(DataFilter("hours", "range", (2, 5))) == [1, 2, 4]


def test_a_formula_with_a_money_format_filters_as_a_number():
    assert only(DataFilter("cost", "ge", 50)) == [2, 5]
    assert only(DataFilter("cost", "range", (20, 30))) == [1, 4]


# ---------------------------------------------------------------- dates


def test_date_conditions_are_before_after_between_and_is():
    assert only(DataFilter("due", "eq", date(2026, 5, 6))) == [1]
    assert only(DataFilter("due", "lt", date(2026, 5, 6))) == [2, 4]
    assert only(DataFilter("due", "gt", date(2026, 5, 6))) == [3, 5]
    assert only(DataFilter("due", "range", (date(2026, 5, 5), date(2026, 5, 7)))) == [1, 2, 3]


@pytest.mark.parametrize(
    ("op", "value", "expected"),
    [
        ("today", None, [1]),
        ("yesterday", None, [2]),
        ("tomorrow", None, [3]),
        ("this_week", None, [1, 2, 3]),  # Mon 4 May - Sun 10 May
        ("last_week", None, [4]),
        ("next_week", None, [5]),
        ("this_month", None, [1, 2, 3, 5]),
        ("last_month", None, [4]),
        ("next_month", None, []),
        ("this_year", None, [1, 2, 3, 4, 5]),
        ("last_year", None, []),
        ("last_days", 2, [1, 2]),  # today and yesterday
        ("next_days", 2, [1, 3]),  # today and tomorrow
        ("last_days", 7, [1, 2, 4]),
        ("next_days", 30, [1, 3, 5]),
    ],
)
def test_relative_date_conditions_count_from_today(op, value, expected):
    assert only(DataFilter("due", op, value)) == expected


def test_the_week_starts_on_the_day_the_argument_says():
    def week(op: Any, start: int) -> list:
        return run(DataQuery(filters=(DataFilter("due", op),)), week_start=start)

    assert week("this_week", 0) == [1, 2, 3]  # Monday first: 4-10 May
    assert week("this_week", 6) == [1, 2, 3]  # Sunday first: 3-9 May
    assert week("last_week", 6) == [4]
    assert week("this_week", 2) == [1, 3, 5]  # Wednesday first: 6-12 May
    assert week("last_week", 2) == [2, 4]  # 29 Apr - 5 May


# ---------------------------------------------------------------- select, multiselect, checkbox, relation


def test_select_and_multiselect_take_any_of_and_none_of():
    assert only(DataFilter("status", "any_of", ("Done", "Doing"))) == [2, 4, 5]
    assert only(DataFilter("status", "none_of", ("Done", "Doing"))) == [1, 3, 6]
    assert only(DataFilter("tags", "any_of", ("Bug",))) == [2, 4]
    assert only(DataFilter("tags", "none_of", ("Bug",))) == [1, 3, 5, 6]


def test_checkbox_is_checked_or_unchecked():
    assert only(DataFilter("done", "checked")) == [2, 5]
    assert only(DataFilter("done", "unchecked")) == [1, 3, 4, 6]


def test_relation_contains_a_row_key():
    assert only(DataFilter("project", "contains", 1)) == [1, 2, 5]
    assert only(DataFilter("project", "contains", 2)) == [3, 6]


def test_the_old_flat_filters_still_mean_all_must_hold():
    old = (DataFilter("status", "eq", "To do"), DataFilter("done", "eq", False), DataFilter("project", "eq", 1))
    assert run(DataQuery(filters=old)) == [1]
    assert DataQuery(filters=old).root == FilterGroup(old, "and")


def test_a_condition_without_its_value_filters_nothing():
    assert only(DataFilter("title", "contains", None)) == [1, 2, 3, 4, 5, 6]
    assert only(DataFilter("status", "any_of", ())) == [1, 2, 3, 4, 5, 6]
    assert only(DataFilter("hours", "range", (None, None))) == [1, 2, 3, 4, 5, 6]


# ---------------------------------------------------------------- groups


def test_or_group_keeps_rows_that_pass_one_condition():
    either = FilterGroup((DataFilter("status", "eq", "Doing"), DataFilter("done", "checked")), "or")
    assert run(DataQuery(filters=(either,))) == [2, 4, 5]
    assert run(DataQuery(filters=(DataFilter("status", "empty"), DataFilter("done", "checked")), match="or")) == [
        2,
        5,
        6,
    ]


def test_nested_groups_combine_and_with_or():
    inner = FilterGroup((DataFilter("hours", "gt", 4), DataFilter("tags", "any_of", ("Docs",))), "or")
    query = DataQuery(filters=(DataFilter("done", "unchecked"), inner))
    assert run(query) == [1, 4]  # not done, and (hours > 4 or Docs)
    deeper = FilterGroup(
        (DataFilter("title", "starts", "p"), FilterGroup((DataFilter("hours", "eq", 3),), "and")), "or"
    )
    assert run(DataQuery(filters=(deeper,))) == [1, 4]


def test_an_empty_group_filters_nothing():
    assert run(DataQuery(filters=(FilterGroup(()), DataFilter("done", "checked")))) == [2, 5]
    assert run(DataQuery(filters=(FilterGroup((), "or"),), match="or")) == [1, 2, 3, 4, 5, 6]


# ---------------------------------------------------------------- limits and checks


def _nest(depth: int) -> FilterGroup:
    group = FilterGroup((DataFilter("title", "contains", "a"),))
    for _ in range(depth - 1):
        group = FilterGroup((group,))
    return group


def test_filters_nested_up_to_the_limit_pass_and_deeper_ones_are_refused():
    check_query(DataQuery(filters=(_nest(MAX_FILTER_DEPTH - 1),)), BY_NAME)
    with pytest.raises(ValueError, match="levels deep"):
        check_query(DataQuery(filters=(_nest(MAX_FILTER_DEPTH),)), BY_NAME)


def test_too_many_filters_are_refused():
    many = tuple(DataFilter("title", "contains", str(i)) for i in range(MAX_FILTERS + 1))
    with pytest.raises(ValueError, match="filters at most"):
        check_query(DataQuery(filters=many), BY_NAME)


@pytest.mark.parametrize(
    "bad",
    [
        DataFilter("nope", "eq", "x"),  # unknown field
        DataFilter("title", "lt", "x"),  # condition of another kind
        DataFilter("done", "contains", "x"),
        DataFilter("status", "today"),
        DataFilter("hours", "eq", "five"),  # value of the wrong type
        DataFilter("hours", "eq", True),
        DataFilter("due", "eq", "2026-05-06"),
        DataFilter("status", "any_of", ("Nope",)),
        DataFilter("status", "any_of", ("Done", "Done")),
        DataFilter("title", "contains", "x" * 500),
        DataFilter("due", "last_days", 0),
        DataFilter("due", "today", 3),
        DataFilter("project", "contains", 99),
        DataFilter("hours", "range", (date(2026, 1, 1), None)),
    ],
)
def test_a_filter_the_field_cannot_take_is_refused(bad):
    with pytest.raises(ValueError, match=r"filter|field|fit"):
        check_query(DataQuery(filters=(bad,)), BY_NAME)


def test_filter_and_group_shapes_are_checked_on_creation():
    mode: Any = "xor"
    item: Any = "title"
    with pytest.raises(ValueError, match="joined with"):
        FilterGroup((), mode)
    with pytest.raises(ValueError, match="joined with"):
        FilterGroup((item,))
    with pytest.raises(ValueError, match="joined with"):
        DataQuery(match=mode)


# ---------------------------------------------------------------- JSON


def test_a_filter_tree_goes_to_json_and_back():
    group = FilterGroup(
        (
            DataFilter("due", "range", (date(2026, 5, 1), date(2026, 5, 9))),
            FilterGroup((DataFilter("status", "any_of", ("Done",)), DataFilter("done", "checked")), "or"),
        )
    )
    wire = filters_to_wire(group)
    assert wire["items"][0] == {"field": "due", "op": "range", "value": ["2026-05-01", "2026-05-09"]}
    assert filters_from_wire(wire, BY_NAME) == group


@pytest.mark.parametrize(
    "wire",
    [
        "title",
        {"items": "x"},
        {"items": [{"field": "nope", "op": "eq", "value": 1}]},
        {"items": [{"field": "title", "op": "lt", "value": "x"}]},
        {"items": [{"field": "hours", "op": "eq", "value": "5"}]},
        {"items": [{"field": "title", "op": "contains", "value": "a", "extra": 1}]},
        {"items": [{"field": "due", "op": "eq", "value": "not a date"}]},
        {"items": [{"field": "due", "op": "eq", "value": 5}]},
        {"mode": "xor", "items": []},
        {"items": [{"items": [{"items": [{"items": []}]}]}]},  # one level too deep
        {"items": [{"field": "title", "op": "contains", "value": "a"}] * (MAX_FILTERS + 1)},
    ],
)
def test_a_bad_filter_tree_is_refused(wire):
    with pytest.raises(ValueError, match=r"\w"):
        filters_from_wire(wire, BY_NAME)


def test_the_fields_list_is_what_the_helpers_use():
    assert len(FIELDS) == len(BY_NAME)
    assert len(ROWS) == 6
