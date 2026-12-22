"""DataView CSV: rows out (guarded against formulas) and rows in (per-type parsing, problems listed, never raised)."""

import csv
import io
from datetime import date

import pytest

from ardor import ViewSpec, csv_to_records, records_to_csv
from ardor.components.dataview import csv as dataview_csv
from ardor.components.dataview.csv import MULTI_SEP

from .data import FIELDS, ROWS


def table(text: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(text)))


def test_export_writes_titles_first_and_the_computed_and_related_values():
    out = table(records_to_csv(FIELDS, ROWS))
    assert out[0] == ["Title", "Status", "Tags", "Due", "Hours", "Done", "Project", "Cost"]
    assert out[1] == ["Write docs", "To do", "Docs", "2026-05-06", "3", "false", "Alpha", "30"]
    assert out[4][2] == f"Docs{MULTI_SEP}Bug"  # several options in one cell
    assert out[3] == ["Ship it", "To do", "", "2026-05-07", "", "false", "Beta", "0"]
    assert len(out) == 7


def test_export_with_a_view_leaves_out_hidden_fields_and_follows_the_order():
    view = ViewSpec("table", hidden=("tags", "cost"), order=("hours", "title"))
    out = table(records_to_csv(FIELDS, ROWS, view=view))
    assert out[0] == ["Hours", "Title", "Status", "Due", "Done", "Project"]
    assert out[2][:2] == ["5", "Fix bug"]


@pytest.mark.parametrize("start", ["=1+1", "+1", "-1+2", "@SUM(A1)", "\tcmd", "\rcmd"])
def test_a_text_cell_that_starts_like_a_formula_leaves_with_a_quote(start):
    rows = ({"id": 1, "title": start},)
    out = table(records_to_csv(FIELDS[:1], rows))
    assert out[1][0] == "'" + start
    assert table(records_to_csv(FIELDS[:1], rows, safe=False))[1][0] == start


def test_a_negative_number_is_not_a_text_and_stays_as_it_is():
    rows = ({"id": 1, "title": "x", "hours": -4},)
    assert table(records_to_csv(FIELDS[:1] + FIELDS[4:5], rows))[1] == ["x", "-4"]


def test_import_reads_a_file_the_export_wrote():
    text = records_to_csv(FIELDS, ROWS)
    rows, problems = csv_to_records(text, FIELDS)
    assert problems == []
    assert [(r["title"], r["status"], r["tags"], r["due"], r["hours"], r["done"], r["project"]) for r in rows] == [
        (r["title"], r["status"], r["tags"], r["due"], r["hours"], r["done"], r["project"]) for r in ROWS
    ]
    assert "cost" not in rows[0]  # a formula is not read back
    assert rows[0] == {
        "title": "Write docs",
        "status": "To do",
        "tags": ("Docs",),
        "due": date(2026, 5, 6),
        "hours": 3,
        "done": False,
        "project": 1,
    }


def test_the_guard_quote_is_taken_off_again_on_import():
    rows, problems = csv_to_records("title\n'=1+1\n'ordinary\n", FIELDS)
    assert problems == []
    assert [r["title"] for r in rows] == ["=1+1", "'ordinary"]


def test_the_header_matches_the_name_or_the_title_ignoring_case_and_skips_other_columns():
    rows, problems = csv_to_records("TITLE,hours ,Colour,Cost\nOne,4,red,99\n", FIELDS)
    assert problems == []
    assert rows == [{"title": "One", "hours": 4}]


def test_the_types_are_read_the_way_a_person_writes_them():
    text = "title,status,tags,due,hours,done,project\nA,done,docs; BUG,2026-01-31,2.5,YES,alpha\nB,,,,,no,\n"
    rows, problems = csv_to_records(text, FIELDS)
    assert problems == []
    assert rows[0] == {
        "title": "A",
        "status": "Done",
        "tags": ("Docs", "Bug"),
        "due": date(2026, 1, 31),
        "hours": 2.5,
        "done": True,
        "project": 1,
    }
    assert rows[1] == {
        "title": "B",
        "status": None,
        "tags": (),
        "due": None,
        "hours": None,
        "done": False,
        "project": None,
    }


def test_a_cell_that_does_not_fit_is_listed_with_its_line_and_the_row_is_left_out():
    text = "title,status,due,hours,done,project\nok,Done,2026-01-01,1,yes,Alpha\nbad,Nope,31/01/2026,many,maybe,Gamma\n"
    rows, problems = csv_to_records(text, FIELDS)
    assert [r["title"] for r in rows] == ["ok"]
    assert [(line, field) for line, field, _ in problems] == [
        (3, "status"),
        (3, "due"),
        (3, "hours"),
        (3, "done"),
        (3, "project"),
    ]
    assert all(message for _, _, message in problems)


def test_a_line_number_counts_the_lines_of_the_file_even_with_a_quoted_line_break():
    text = 'title,hours\n"two\nlines",1\nx,y\n'
    rows, problems = csv_to_records(text, FIELDS)
    assert rows == [{"title": "two\nlines", "hours": 1}]
    assert problems[0][:2] == (4, "hours")


def test_two_columns_for_one_field_and_a_file_with_no_header_are_a_problem_not_an_exception():
    assert csv_to_records("title,Title\na,b\n", FIELDS)[1][0][0] == 1
    assert csv_to_records("", FIELDS) == ([], [])


def test_a_file_that_is_too_big_is_refused_with_a_problem(monkeypatch):
    monkeypatch.setattr(dataview_csv, "MAX_CSV_CHARS", 20)
    assert csv_to_records("title\n" + "x" * 30, FIELDS) == ([], [(0, "", "the file is larger than 20 characters")])


def test_too_many_rows_stop_the_reading_with_a_problem(monkeypatch):
    monkeypatch.setattr(dataview_csv, "MAX_CSV_ROWS", 2)
    rows, problems = csv_to_records("title\na\nb\nc\nd\n", FIELDS)
    assert [r["title"] for r in rows] == ["a", "b"]
    assert problems == [(4, "", "more than 2 rows")]


def test_a_text_cell_longer_than_the_field_allows_and_the_byte_order_mark_are_handled():
    rows, problems = csv_to_records("﻿title\nfine\n", FIELDS)
    assert rows == [{"title": "fine"}]
    assert problems == []
    rows, problems = csv_to_records("title\n" + "x" * 20_000 + "\n", FIELDS)
    assert rows == []
    assert problems[0][1] == "title"
