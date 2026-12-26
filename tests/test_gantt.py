"""Gantt: task and range limits, change and open events validated against the tasks, read-only without on_change."""

from datetime import date, datetime
from typing import Any

import pytest

from ardor import App, Gantt, GanttTask, State
from ardor.components import gantt as limits
from ardor.l10n import L10n, using
from ardor.testing import Tester

D = date(2026, 3, 2)
TASKS = (
    GanttTask("a", "Design", D, date(2026, 3, 6), progress=100, group="Plan"),
    GanttTask("b", "Build", date(2026, 3, 9), date(2026, 3, 20), progress=40, color="#3366cc", depends=("a",)),
    GanttTask("c", "Ship", date(2026, 3, 23), date(2026, 3, 23), depends=("b",)),
)


class Plan(State):
    tasks: tuple[GanttTask, ...] = TASKS
    changes: tuple[tuple[str, date, date], ...] = ()
    opened: str = ""

    def change(self, task_id: str, start: date, end: date) -> None:
        self.changes = (*self.changes, (task_id, start, end))

    def open(self, task_id: str) -> None:
        self.opened = task_id


def make_tester(**kwargs) -> Tester:
    return Tester(App(Plan(), lambda s: Gantt(s.tasks, on_change=Plan.change, on_open=Plan.open, key="g", **kwargs)))


def test_task_with_end_before_start_raises():
    with pytest.raises(ValueError, match="start"):
        GanttTask("x", "X", date(2026, 3, 5), date(2026, 3, 4))


@pytest.mark.parametrize(
    ("start", "end"),
    [("2026-03-01", date(2026, 3, 2)), (datetime(2026, 3, 1), date(2026, 3, 2)), (None, None)],
)
def test_task_dates_must_be_dates(start, end):
    with pytest.raises(ValueError, match="dates"):
        GanttTask("x", "X", start, end)


def test_task_outside_the_limits_raises():
    with pytest.raises(ValueError, match="outside"):
        GanttTask("x", "X", date(1800, 1, 1), date(1800, 1, 2))
    with pytest.raises(ValueError, match="outside"):
        GanttTask("x", "X", D, date(2060, 1, 1))  # longer than the span limit


@pytest.mark.parametrize("progress", [-1, 101, True, "50", float("nan")])
def test_task_progress_must_be_a_percentage(progress):
    with pytest.raises(ValueError, match="progress"):
        GanttTask("x", "X", D, D, progress=progress)


def test_task_color_must_be_a_hex_color():
    with pytest.raises(ValueError, match="color"):
        GanttTask("x", "X", D, D, color="red")


def test_duplicate_ids_unknown_dependencies_and_too_many_tasks_raise():
    with pytest.raises(ValueError, match="unique"):
        Gantt([TASKS[0], TASKS[0]])
    with pytest.raises(ValueError, match="depends"):
        Gantt([GanttTask("x", "X", D, D, depends=("nope",))])
    with pytest.raises(ValueError, match="depends"):
        Gantt([GanttTask("x", "X", D, D, depends=("x",))])
    many = [GanttTask(str(i), "T", D, D) for i in range(limits.MAX_TASKS + 1)]
    with pytest.raises(ValueError, match="at most"):
        Gantt(many)


def test_scale_must_be_known():
    year: Any = "year"
    with pytest.raises(ValueError, match="scale"):
        Gantt(TASKS, scale=year)


def test_range_covers_every_task_and_follows_given_dates():
    props = Gantt(TASKS).props
    assert (props["start"], props["end"]) == ("2026-02-28", "2026-03-30")
    wide = Gantt(TASKS, start=date(2026, 1, 1), end=date(2026, 6, 1)).props
    assert (wide["start"], wide["end"]) == ("2026-01-01", "2026-06-01")
    narrow = Gantt(TASKS, start=date(2026, 3, 10), end=date(2026, 3, 11)).props
    assert (narrow["start"], narrow["end"]) == ("2026-03-02", "2026-03-23")


def test_task_data_reaches_the_page():
    task = Gantt(TASKS).props["tasks"][1]
    assert task == {
        "id": "b",
        "title": "Build",
        "start": "2026-03-09",
        "end": "2026-03-20",
        "progress": 40,
        "color": "#3366cc",
        "depends": ["a"],
    }


def test_change_gives_the_handler_real_dates():
    t = make_tester()
    t.send("g", "change", ["b", "2026-03-10", "2026-03-24"])
    assert t.state.changes == (("b", date(2026, 3, 10), date(2026, 3, 24)),)


@pytest.mark.parametrize(
    "bad",
    [
        ["nope", "2026-03-10", "2026-03-24"],  # unknown task
        ["b", "2026-03-24", "2026-03-10"],  # end before start
        ["b", "2026-02-30", "2026-03-10"],  # not a real date
        ["b", "03/10/2026", "2026-03-24"],
        ["b", 20260310, "2026-03-24"],
        ["b", "1800-01-01", "1800-01-05"],  # outside the limits
        ["b", "2026-03-01", "2060-03-01"],  # longer than the span limit
        [["b"], "2026-03-10", "2026-03-24"],
        ["b", "2026-03-10"],
        "b",
        None,
    ],
)
def test_invalid_change_is_refused(bad):
    t = make_tester()
    t.send("g", "change", bad)
    assert t.state.changes == ()


def test_open_receives_known_ids_only():
    t = make_tester()
    t.send("g", "open", "c")
    assert t.state.opened == "c"
    for bad in ("nope", ["c"], None):
        t.send("g", "open", bad)
    assert t.state.opened == "c"


def test_without_on_change_the_chart_is_read_only():
    t = Tester(App(Plan(), lambda s: Gantt(s.tasks, key="g")))
    assert "editable" not in t.find("g").props
    with pytest.raises(LookupError):
        t.send("g", "change", ["b", "2026-03-10", "2026-03-24"])
    assert t.state.changes == ()


def test_on_change_marks_the_chart_editable():
    assert make_tester().find("g").props["editable"] is True


def test_the_weeks_begin_on_first_day_or_where_the_locale_says():
    with using(L10n.build("en")):  # a locale that says nothing
        assert Gantt(TASKS).props["first_day"] == 1
    with using(L10n.build("en-US")):
        assert Gantt(TASKS).props["first_day"] == 0
        assert Gantt(TASKS, first_day=6).props["first_day"] == 6
    for bad in (7, -1, True):
        with pytest.raises(ValueError, match="first_day"):
            Gantt(TASKS, first_day=bad)
