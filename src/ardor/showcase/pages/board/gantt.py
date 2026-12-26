"""The Gantt page."""

from __future__ import annotations

from datetime import date, timedelta

from ardor import Gantt, GanttTask, Text, ToggleGroup

from ...components import demo, page
from ...registry import docs
from .state import GanttState


def gantt_plan(s):
    yield ToggleGroup(GanttState.scale, [("day", "Day"), ("week", "Week"), ("month", "Month")], required=True)
    yield Gantt(s.gantt.tasks, scale=s.gantt.scale, on_change=GanttState.change, on_open=GanttState.open, width="100%")
    yield Text(s.gantt.last, muted=True, size="sm")
    if s.gantt.opened:
        yield Text(f"Opened: {s.gantt.opened}", muted=True, size="sm")


def gantt_read_only(s):
    yield Gantt(s.gantt.tasks, scale="month", today=False, height=64, label="Read-only plan", width="100%")


def gantt_sizes(s):
    today = date.today()
    tasks = [
        GanttTask("a", "Draft", today, today + timedelta(days=3), 60, group="Writing"),
        GanttTask("b", "Review", today + timedelta(days=4), today + timedelta(days=8), 0, "#f59e0b", "Writing", ("a",)),
    ]
    yield Gantt(tasks, scale="day", on_change=GanttState.change, height=52, width="100%")


@docs("board", "Gantt")
def gantt(s):
    yield page(
        "Gantt",
        "Bars over a time axis, with groups, progress and dependency arrows. Drag a bar to move it, an edge to change "
        "its start or end. Up and Down move between bars, Alt+Left and Right move one by a day, Shift+Alt+Left and "
        "Right change its end.",
        demo(
            gantt_plan,
            "Project plan",
            "`on_change(state, task_id, start, end)` receives real dates, checked against the tasks and the limits. "
            "The title column stays in place while the chart scrolls; groups collapse.",
        ),
        demo(
            gantt_read_only, "Read only", "Without `on_change` the bars do not drag. `height` makes the chart scroll."
        ),
        demo(gantt_sizes, "Day scale", "Weekends are shaded and the line marks today.", width=44),
        props={
            "tasks": "List of `GanttTask(id, title, start, end, progress, color, group, depends)`; `end` is included.",
            "start": "First day shown. Without it, the first task with some room. The range always covers every task.",
            "end": "Last day shown. Without it, the last task with some room.",
            "scale": "`day` (weekends shaded), `week` or `month`.",
            "first_day": "First day of the weeks of the week scale: 0 Sunday, 1 Monday to 6 Saturday. By default, the "
            "one of the app's locale.",
            "on_change": "Handler `(state, task_id, start, end)` for a moved or resized bar. Without it bars stay put.",
            "on_open": "Handler `(state, task_id)` for a click or Enter on a bar.",
            "today": "`True` draws a line on today; a `datetime.date` draws it on that day.",
            "height": "Height of the chart (a number in steps of 0.25rem, or a CSS length); it scrolls past that.",
        },
        also=("GanttTask",),
    )
