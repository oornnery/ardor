"""DataView formulas over dates and lists, and rollups of dates. `today` is Wednesday 2026-05-06 here."""

from datetime import date, datetime

import pytest

from ardor import DataField, formula_error
from ardor.components.dataview.formula import ERR, evaluate, parse
from ardor.components.dataview.records import records, rollup

TODAY = date(2026, 5, 6)
ENV = {
    "due": date(2026, 5, 10),
    "start": date(2026, 5, 1),
    "none": "",
    "tags": ("a", "b", "c"),
    "empty": (),
    "n": 3,
    "name": "abc",
}


def run(text: str) -> object:
    return evaluate(text, ENV, TODAY)


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("today()", TODAY),
        ("days(due, today())", 4),
        ("days(start, due)", -9),
        ("due - start", 9),
        ("due + 2", date(2026, 5, 12)),
        ("2 + due", date(2026, 5, 12)),
        ("due - 10", date(2026, 4, 30)),
        ("add_days(due, 30)", date(2026, 6, 9)),
        ("add_days(due, -10)", date(2026, 4, 30)),
        ("year(due)", 2026),
        ("month(due)", 5),
        ("day(due)", 10),
        ("weekday(today())", 2),
        ("weekday(due)", 6),
        ("due > start", True),
        ("due < start", False),
        ("due >= '2026-05-10'", True),
        ("start < '2026-05-02'", True),
        ("if(due < today(), 'late', 'ok')", "ok"),
        ("len(tags)", 3),
        ("len(empty)", 0),
        ("len(name)", 3),
        ("contains(tags, 'b')", True),
        ("contains(tags, 'z')", False),
        ("contains(name, 'bc')", True),
        ("join(tags)", "a, b, c"),
        ("join(tags, ' / ')", "a / b / c"),
        ("join(tags, sep='-')", "a-b-c"),
        ("join(empty)", ""),
    ],
)
def test_formula_functions_give_the_value(text, want):
    assert run(text) == want


@pytest.mark.parametrize(
    "text",
    [
        "days(due, 3)",
        "days(none, due)",
        "add_days(due, 1.5)",
        "add_days(due, True)",
        "add_days(3, 1)",
        "year(n)",
        "due + due",
        "3 - due",
        "due * 2",
        "due < 3",
        "due < 'soon'",
        "len(n)",
        "contains(n, 1)",
        "contains(name, 1)",
        "join(n)",
        "join(tags, 3)",
        "join(name)",
        "add_days(due, 99999999)",
        "sum(due)",
    ],
)
def test_wrong_types_give_the_error_state_not_an_exception(text):
    assert run(text) is ERR


def test_today_is_the_real_day_without_an_injected_one():
    assert evaluate("today()", {}) == date.today()
    assert evaluate("today()", {}, TODAY) == TODAY


@pytest.mark.parametrize(
    "text",
    [
        "due.year",
        "due.__class__",
        "__import__('os')",
        "today().year",
        "lambda: 1",
        "[x for x in tags]",
        "{1: 2}",
        "f'{due}'",
        "tags[0]",
        "import os",
        "eval('1')",
        "open('x')",
        "join(tags, end='')",
        "len(tags, 1)",
        "today(1)",
        "days(due)",
        "add_days(due)",
        "sum()",
        "contains(tags)",
        "year()",
        "(lambda: 1)()",
        "due ** 2",
        "tags if n else 1",
    ],
)
def test_the_whitelist_stays_closed_and_arity_is_checked_when_the_text_is_parsed(text):
    with pytest.raises(ValueError, match=r"."):
        parse.__wrapped__(text)
    assert formula_error(text, ENV) is not None
    assert evaluate(text, ENV, TODAY) is ERR


def test_formula_error_accepts_what_the_evaluator_runs():
    for text in ("days(due, today())", "join(tags, sep=', ')", "weekday(start) + 1", "contains(tags, 'a')"):
        assert formula_error(text, ENV) is None
    assert formula_error("days(due, today", ENV) is not None
    assert formula_error("days(nope, today())", ENV) == "unknown field 'nope'"


# ---------------------------------------------------------------- in a table


def test_records_compute_date_formulas_from_date_fields_and_list_fields():
    fields = (
        DataField("title"),
        DataField("due", type="date"),
        DataField("tags", type="multiselect", options=("a", "b")),
        DataField("left", type="formula", formula="days(due, today())"),
        DataField("label", type="formula", formula="join(tags, '+') + ':' + len(tags)"),
        DataField("late", type="formula", formula="if(due < today(), 'late', '')"),
    )
    rows = [
        {"id": 1, "title": "x", "due": date(2026, 5, 9), "tags": ("a", "b")},
        {"id": 2, "title": "y", "due": datetime(2026, 5, 1, 9, 30), "tags": ()},
        {"id": 3, "title": "z", "due": None, "tags": ("a",)},
    ]
    first, second, third = (r.values for r in records(rows, fields, today=TODAY))
    assert first["left"] == 3
    assert second["left"] == -5
    assert third["left"] is ERR  # no date: the cell shows the error
    assert second["late"] == "late"
    assert first["late"] == ""


# ---------------------------------------------------------------- rollups


@pytest.mark.parametrize(
    ("fn", "want"),
    [
        ("min", date(2026, 5, 1)),
        ("max", date(2026, 5, 10)),
        ("earliest", date(2026, 5, 1)),
        ("latest", date(2026, 5, 10)),
    ],
)
def test_rollup_of_dates_gives_a_date(fn, want):
    values = [date(2026, 5, 4), None, datetime(2026, 5, 10, 8, 0), date(2026, 5, 1)]
    assert rollup(fn, values) == want


def test_rollup_of_dates_ignores_empty_and_is_none_without_any():
    assert rollup("latest", [None, ""]) is None


@pytest.mark.parametrize(
    ("fn", "values"),
    [
        ("sum", [date(2026, 5, 1)]),
        ("avg", [date(2026, 5, 1)]),
        ("earliest", [3, 4]),
        ("latest", [date(2026, 5, 1), 4]),
        ("min", [date(2026, 5, 1), 4]),
    ],
)
def test_rollup_of_the_wrong_kind_is_an_error_cell(fn, values):
    assert rollup(fn, values) is ERR


def test_rollup_field_accepts_the_date_names_and_shows_the_date_in_the_locale():
    field = DataField("first", type="rollup", relation="items", fn="earliest", field="due")
    assert field.fn == "earliest"
    assert field.show(date(2026, 5, 1)) == "01/05/2026" or "2026" in field.show(date(2026, 5, 1))
    assert not field.numeric([date(2026, 5, 1)])
    with pytest.raises(ValueError, match="fn in"):
        DataField("x", type="rollup", relation="items", fn="median", field="due")
