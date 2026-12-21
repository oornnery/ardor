"""Rows and fields shared by the DataView tests. "Today" in them is Wednesday 2026-05-06."""

from datetime import date

from ardor import DataField, DataQuery, ViewSpec
from ardor.components.dataview_fields import check_fields
from ardor.components.dataview_query import shown
from ardor.components.dataview_records import records

TODAY = date(2026, 5, 6)
PROJECTS = ({"id": 1, "name": "Alpha"}, {"id": 2, "name": "Beta"})

ROWS = (
    {"id": 1, "title": "Write docs", "status": "To do", "tags": ("Docs",), "due": date(2026, 5, 6), "hours": 3,
     "done": False, "project": 1},
    {"id": 2, "title": "Fix bug", "status": "Done", "tags": ("Bug",), "due": date(2026, 5, 5), "hours": 5,
     "done": True, "project": 1},
    {"id": 3, "title": "Ship it", "status": "To do", "tags": (), "due": date(2026, 5, 7), "hours": None,
     "done": False, "project": 2},
    {"id": 4, "title": "Plan", "status": "Doing", "tags": ("Docs", "Bug"), "due": date(2026, 4, 30), "hours": 2,
     "done": False, "project": None},
    {"id": 5, "title": "Review", "status": "Done", "tags": (), "due": date(2026, 5, 11), "hours": 10,
     "done": True, "project": 1},
    {"id": 6, "title": "Retro", "status": None, "tags": (), "due": None, "hours": 0, "done": False, "project": 2},
)  # fmt: skip

FIELDS = (
    DataField("title"),
    DataField("status", type="select", options=("To do", "Doing", "Done")),
    DataField("tags", type="multiselect", options=("Docs", "Bug")),
    DataField("due", type="date"),
    DataField("hours", type="number"),
    DataField("done", type="checkbox"),
    DataField("project", type="relation", to=PROJECTS, to_label="name"),
    DataField("cost", type="formula", formula="hours * 10", format="money"),
)
BY_NAME = check_fields(FIELDS)
VIEWS = (
    ViewSpec("table"),
    ViewSpec("board", group_by="status"),
    ViewSpec("list", group_by="status"),
    ViewSpec("gallery"),
    ViewSpec("calendar", date="due"),
)


def keys(recs) -> list:
    return [r.key for r in recs]


def run(query: DataQuery | None = None, *, rows=ROWS, week_start: int = 0) -> list:
    """The keys of the rows a query shows, with "today" fixed."""
    recs = records(rows, FIELDS)
    return keys(shown(recs, BY_NAME, query or DataQuery(), today=TODAY, week_start=week_start))
