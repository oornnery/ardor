"""Sample data of the DataView and EventCalendar pages. The dates are around today, so a month always has events."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from ardor import CalendarEvent, DataFilter, DataQuery, FilterGroup, ViewSpec

from ...data.media import PHOTO, PHOTO_GREEN, PHOTO_WARM

TODAY = date.today()
STATUS = ("To do", "In progress", "Review", "Done")
PRIORITY = ("Low", "Medium", "High")
OWNERS = ("Ann", "Ben", "Cara", "Dan")
TAGS = ("Design", "Backend", "Bug", "Docs")
COVERS = (PHOTO, PHOTO_WARM, PHOTO_GREEN)


def _task(n: int, title: str, status: str, priority: str, owner: str, due: int | None, hours: int, tags=()) -> dict:
    return {
        "id": n,
        "title": title,
        "status": status,
        "priority": priority,
        "owner": owner,
        "due": TODAY + timedelta(days=due) if due is not None else None,
        "hours": hours,
        "done": status == "Done",
        "tags": tags,
        "cover": COVERS[n % len(COVERS)],
    }


TASKS = (
    _task(1, "Design the login screen", "In progress", "High", "Ann", 2, 6, ("Design",)),
    _task(2, "Write the API docs", "To do", "Medium", "Ben", 5, 8, ("Docs",)),
    _task(3, "Fix the date picker bug", "Review", "High", "Cara", 1, 3, ("Bug",)),
    _task(4, "Set up the CI pipeline", "Done", "Medium", "Dan", -3, 5, ("Backend",)),
    _task(5, "Plan the next sprint", "To do", "Low", "Ann", 9, 2),
    _task(6, "Review the pull requests", "In progress", "Medium", "Ben", 0, 4, ("Backend",)),
    _task(7, "Add dark mode colors", "Done", "Low", "Cara", -6, 7, ("Design",)),
    _task(8, "Speed up the search", "To do", "High", "Dan", 12, 10, ("Backend", "Bug")),
    _task(9, "Record the demo video", "Review", "Low", "Ann", 15, 5, ("Docs",)),
    _task(10, "Triage the open issues", "In progress", "Medium", "Cara", 3, 3, ("Bug",)),
)

BIG_ROWS = 20_000  # more than the table draws at once: it keeps a window of them
BIG_TASKS = tuple(
    {**_task(n, f"Task {n}", STATUS[n % 4], PRIORITY[n % 3], OWNERS[n % 4], n % 90 - 30, n % 12 + 1), "cover": ""}
    for n in range(1, BIG_ROWS + 1)
)

TASK_VIEWS = (
    ViewSpec("table"),
    ViewSpec("board", group_by="status"),
    ViewSpec("list", group_by="status"),
    ViewSpec("gallery", cover="cover", fields=("status", "owner", "due")),
    ViewSpec("calendar", date="due"),
)
# Not done, and (high priority or due within a week), by owner and then by most hours.
TASK_QUERY = DataQuery(
    filters=(
        DataFilter("status", "none_of", ("Done",)),
        FilterGroup((DataFilter("priority", "any_of", ("High",)), DataFilter("due", "next_days", 7)), "or"),
    ),
    sort=(("owner", "asc"), ("hours", "desc")),
)

PROJECTS = (
    {"id": 1, "name": "Website"},
    {"id": 2, "name": "Mobile app"},
    {"id": 3, "name": "Data pipeline"},
)

PEOPLE = (
    {"id": "ann", "name": "Ann", "role": "Design"},
    {"id": "ben", "name": "Ben", "role": "Backend"},
    {"id": "cara", "name": "Cara", "role": "Docs"},
)

WORK = (
    {"id": 1, "title": "Landing page", "project": 1, "team": ("ann",), "hours": 12, "rate": 45},
    {"id": 2, "title": "Checkout flow", "project": 1, "team": ("ann", "ben"), "hours": 20, "rate": 60},
    {"id": 3, "title": "Push notifications", "project": 2, "team": ("ben",), "hours": 8, "rate": 60},
    {"id": 4, "title": "Offline mode", "project": 2, "team": ("ben", "cara"), "hours": 16, "rate": 55},
    {"id": 5, "title": "Nightly import", "project": 3, "team": ("cara",), "hours": 6, "rate": 50},
    {"id": 6, "title": "Unassigned idea", "project": None, "team": (), "hours": 0, "rate": 50},
)

FORMULA = "hours * rate"


def _step(n: int, title: str, status: str, owner: str, start: int | None, days: int, hours: int, project: int) -> dict:
    """A plan row: a bar from `start` days from today, `days` long (no `start`: not scheduled yet)."""
    first = TODAY + timedelta(days=start) if start is not None else None
    return {
        "id": n,
        "title": title,
        "status": status,
        "owner": owner,
        "start": first,
        "end": first + timedelta(days=days) if first else None,
        "hours": hours,
        "budget": hours * 50,
        "project": project,
        "tags": (),
        "done": status == "Done",
    }


PLAN = (
    _step(1, "Research", "Done", "Ann", -20, 6, 24, 1),
    _step(2, "Wireframes", "Done", "Ann", -12, 5, 18, 1),
    _step(3, "Landing page", "In progress", "Ben", -5, 12, 40, 1),
    _step(4, "Checkout flow", "In progress", "Ben", 2, 14, 56, 1),
    _step(5, "Push notifications", "To do", "Cara", 5, 9, 30, 2),
    _step(6, "Offline mode", "To do", "Cara", 16, 18, 64, 2),
    _step(7, "Nightly import", "Review", "Dan", -3, 6, 16, 3),
    _step(8, "Data quality checks", "To do", "Dan", 12, 10, 28, 3),
    _step(9, "Beta feedback", "To do", "Ann", 35, 7, 20, 2),
    _step(10, "Launch", "To do", "Ben", 50, 1, 8, 1),
    _step(11, "Write the handbook", "To do", "Cara", None, 0, 12, 3),
    _step(12, "Pick a vendor", "Review", "Dan", None, 0, 6, 2),
)
PLAN_VIEWS = (
    ViewSpec("table"),
    ViewSpec("timeline", start="start", end="end", scale="week"),
    ViewSpec("form", fields=("title", "status", "owner", "start", "end", "hours", "budget", "project", "tags", "done")),
    ViewSpec("chart", chart="bar", x="status", y="hours", agg="sum"),
)


def _event(n: int, title: str, day: int, hour: int | None = None, span: int = 0, color=None) -> CalendarEvent:
    start = TODAY + timedelta(days=day)
    if hour is not None:
        return CalendarEvent(f"e{n}", title, datetime.combine(start, time(hour)), color=color)
    return CalendarEvent(f"e{n}", title, start, start + timedelta(days=span) if span else None, color)


EVENTS = (
    _event(1, "Team standup", 0, 9),
    _event(2, "Design review", 0, 14, color="info"),
    _event(3, "Release v1.2", 2, color="success"),
    _event(4, "Offsite", 4, span=2, color="warning"),
    _event(5, "Write the report", 4),
    _event(6, "Dentist", 6, 16, color="secondary"),
    _event(7, "Sprint planning", -2, 10),
    _event(8, "Bug bash", -5, color="destructive"),
    _event(9, "Roadmap talk", 9, 11, color="info"),
    _event(10, "Pay the invoices", 11),
    _event(11, "Coffee with Sam", 0),
    _event(12, "Gym", 0, 18, color="secondary"),
    _event(13, "Call the bank", 0, 12),
)
