"""DataView sort: several keys, stable, empty values last, numbers as numbers, dates as dates, and the Sort menu."""

import pytest
from dataview_data import BY_NAME, FIELDS, ROWS, run

from ardor import App, DataQuery, DataView, State
from ardor.components.dataview_query import check_query
from ardor.components.dataview_sort import MAX_SORTS
from ardor.testing import Tester


def by(*sort) -> list:
    return run(DataQuery(sort=sort))


def test_numbers_sort_as_numbers_and_empty_values_go_last_in_both_directions():
    assert by("hours") == [6, 4, 1, 2, 5, 3]  # 10 after 5, not after 1
    assert by(("hours", "desc")) == [5, 2, 1, 4, 6, 3]


def test_dates_sort_as_dates():
    assert by("due") == [4, 2, 1, 3, 5, 6]
    assert by(("due", "desc")) == [5, 3, 1, 2, 4, 6]


def test_the_second_key_orders_rows_the_first_one_leaves_equal():
    assert by("status", ("hours", "desc")) == [4, 5, 2, 1, 3, 6]


def test_rows_equal_in_every_key_keep_their_order():
    assert by("done") == [1, 3, 4, 6, 2, 5]
    assert by(("done", "desc")) == [2, 5, 1, 3, 4, 6]


def test_the_first_sort_form_is_still_accepted():
    assert DataQuery(sort="hours", desc=True) == DataQuery(sort=(("hours", "desc"),))
    assert run(DataQuery(sort="hours", desc=True)) == by(("hours", "desc"))


@pytest.mark.parametrize(
    "bad",
    [
        (("hours", "up"),),
        (("hours", "asc", "x"),),
        ("hours", "hours"),
        (5,),
        tuple(f"f{i}" for i in range(MAX_SORTS + 1)),
    ],
)
def test_a_bad_sort_is_refused(bad):
    with pytest.raises(ValueError, match="sort takes"):
        DataQuery(sort=bad)


def test_a_sort_on_an_unknown_field_is_refused_by_the_check():
    with pytest.raises(ValueError, match="unknown field"):
        check_query(DataQuery(sort="nope"), BY_NAME)


class Db(State):
    query: DataQuery = DataQuery()


def make() -> Tester:
    def page(s: Db):
        yield DataView(ROWS, FIELDS, query=Db.query, key="dv")

    return Tester(App(Db(), page))


def test_the_sort_menu_adds_changes_flips_moves_and_removes_keys():
    t = make()
    t.send("dv-sort-add", "click")
    t.send("dv-sort-add", "click")
    assert t.state.query.sort == (("title", "asc"), ("status", "asc"))
    t.send("dv-sort-1-field", "change", "hours")
    t.send("dv-sort-1-dir", "click")
    assert t.state.query.sort == (("title", "asc"), ("hours", "desc"))
    t.send("dv-sort-1-up", "click")
    assert t.state.query.sort == (("hours", "desc"), ("title", "asc"))
    t.send("dv-sort-0-down", "click")
    t.send("dv-sort-0-remove", "click")
    assert t.state.query.sort == (("hours", "desc"),)
    t.send("dv-sort-clear", "click")
    assert t.state.query.sort == ()


def test_the_sort_menu_refuses_an_unknown_field_and_a_field_used_twice():
    t = make()
    t.send("dv-sort-add", "click")
    t.send("dv-sort-add", "click")
    for bad in ("nope", 3, ["hours"]):
        t.send("dv-sort-0-field", "change", bad)
    t.send("dv-sort-0-field", "change", "status")  # already key 1
    assert t.state.query.sort == (("title", "asc"), ("status", "asc"))
