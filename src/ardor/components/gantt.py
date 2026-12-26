"""Gantt: bars over a time axis, with groups, dependencies and progress. Drag a bar to move it or an edge to resize."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from functools import wraps
from typing import Any, Literal

from ..l10n import current, pick
from ..tree import Node
from ._validate import _DATE_RE, _clean_color, _today

type Handler = Callable[..., Any]

MAX_TASKS = 500
MIN_DATE = date(1970, 1, 1)  # sane range for any date
MAX_DATE = date(2200, 12, 31)
MAX_SPAN_DAYS = 3660  # the chart (and so any task) covers at most about ten years
SCALES = ("day", "week", "month")
MONDAY = 1  # as `first_day` counts
PAD_BEFORE = timedelta(days=2)  # room around the tasks when `start` and `end` are not given
PAD_AFTER = timedelta(days=7)


def _is_day(value: object) -> bool:
    return isinstance(value, date) and not isinstance(value, datetime)


def _is_percent(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= 100


def _check_span(start: date, end: date, what: str) -> None:
    if not (_is_day(start) and _is_day(end)):
        raise ValueError(f"{what}: start and end must be dates")
    if start > end:
        raise ValueError(f"{what}: start must not come after end")
    if start < MIN_DATE or end > MAX_DATE or (end - start).days >= MAX_SPAN_DAYS:
        raise ValueError(f"{what}: dates outside {MIN_DATE} to {MAX_DATE}, or longer than {MAX_SPAN_DAYS} days")


@dataclass(frozen=True, slots=True)
class GanttTask:
    """`Gantt` task: unique `id`, `title`, first and last day (`end` included). `progress` is 0 to 100, `color` a
    `#rrggbb`, `group` the section it lists under and `depends` the ids of tasks that must finish first."""

    id: str
    title: str
    start: date
    end: date
    progress: float | None = None
    color: str | None = None
    group: str | None = None
    depends: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id or not isinstance(self.title, str):
            raise ValueError("GanttTask needs a text id and title")
        _check_span(self.start, self.end, f"GanttTask {self.id!r}")
        if self.progress is not None and not _is_percent(self.progress):
            raise ValueError("GanttTask: progress must be a number from 0 to 100")
        if self.color is not None:
            _clean_color(self.color)
        object.__setattr__(self, "depends", tuple(self.depends))


def _task_json(task: GanttTask) -> dict[str, Any]:
    fields = {
        "id": task.id,
        "title": task.title,
        "start": task.start.isoformat(),
        "end": task.end.isoformat(),
        "progress": task.progress,
        "color": task.color,
        "group": task.group,
        "depends": list(task.depends) or None,
    }
    return {k: v for k, v in fields.items() if v is not None}


def _check_tasks(tasks: tuple[GanttTask, ...]) -> None:
    if len(tasks) > MAX_TASKS:
        raise ValueError(f"Gantt: at most {MAX_TASKS} tasks")
    ids = [t.id for t in tasks]
    if len(set(ids)) != len(ids):
        raise ValueError("Gantt: task ids must be unique")
    for task in tasks:
        if task.id in task.depends or not set(task.depends) <= set(ids):
            raise ValueError(f"Gantt: task {task.id!r} depends on itself or on an unknown task")


def _chart_range(tasks: tuple[GanttTask, ...], start: date | None, end: date | None, anchor: date) -> tuple[date, date]:
    """The shown range: `start` and `end` when given, else the tasks plus some room; always covers every task."""
    if not tasks:
        first = start or end or anchor
        return first, end or first + PAD_AFTER
    low = min(t.start for t in tasks)
    high = max(t.end for t in tasks)
    first = min(start or low - PAD_BEFORE, low)
    last = max(end or high + PAD_AFTER, high)
    _check_span(first, last, "Gantt")
    return first, last


def _clean_change(tasks: tuple[GanttTask, ...]) -> Callable[[Any], tuple[str, date, date]]:
    ids = {t.id for t in tasks}

    def clean(data: Any) -> tuple[str, date, date]:
        if not isinstance(data, (list, tuple)) or len(data) != 3:
            raise ValueError("invalid task change")
        task_id, *days = data
        if task_id not in ids or not all(isinstance(d, str) and _DATE_RE.match(d) for d in days):
            raise ValueError("unknown task or invalid date")
        start, end = (date.fromisoformat(d) for d in days)  # a real date, or ValueError
        _check_span(start, end, "task change")
        return task_id, start, end

    return clean


def _spread(handler: Handler) -> Handler:
    """`handler(state, task_id, start, end)` from the single value the session passes (keeps name and owner)."""

    @wraps(handler)
    def run(state: Any, change: tuple[str, date, date]) -> Any:
        return handler(state, *change)

    return run


def _first_day(first_day: int | None) -> int:
    locale = current().locale
    if first_day is None:
        return MONDAY if locale.week_start is None else locale.first_day
    if isinstance(first_day, bool) or first_day not in range(7):
        raise ValueError("Gantt: first_day is a weekday from 0 (Sunday) to 6 (Saturday)")
    return first_day


class Gantt(Node):
    """Bars over a time axis: a title column on the left (collapsible groups), the axis and one bar per task.

    `Gantt(s.tasks, scale="week", on_change=Plan.change, on_open=Plan.open)`. `scale` is `"day"` (weekends shaded),
    `"week"` or `"month"`; the weeks begin on `first_day` (0 Sunday, 1 Monday ... 6 Saturday), by default the week
    start of the app's locale (Monday when it has none). `start` and `end` set the shown range (it always covers every
    task). `today=True` draws a line on today; a `date` draws it on that day. Dependencies draw as elbow arrows from
    the end of one bar to the start of the next.
    With `on_change(state, task_id, start, end)` bars drag (move, or edges for start and end, snapped to days) and
    the handler receives real dates already checked against the tasks and the limits; without it the chart is
    read-only. Click or Enter on a bar runs `on_open(state, task_id)`. Keyboard: Up and Down move between tasks;
    Alt+Left and Alt+Right move the task by a day, Shift+Alt+Left and Right change its end.
    """

    kind = "gantt"

    def __init__(
        self,
        tasks: Iterable[GanttTask],
        *,
        start: date | None = None,
        end: date | None = None,
        scale: Literal["day", "week", "month"] = "week",
        on_change: Handler | None = None,
        on_open: Handler | None = None,
        today: bool | date = True,
        first_day: int | None = None,
        height: float | str | None = None,
        label: str | None = None,
        **props: Any,
    ) -> None:
        if scale not in SCALES:
            raise ValueError(f"Gantt: scale must be one of {', '.join(SCALES)}")
        items = tuple(tasks)
        _check_tasks(items)
        shown = date.today() if today is True else today or None
        first, last = _chart_range(items, start, end, shown or date.today())
        super().__init__(
            tasks=[_task_json(t) for t in items],
            start=first.isoformat(),
            end=last.isoformat(),
            scale=scale,
            today=_today(shown),
            first_day=_first_day(first_day),
            editable=True if on_change else None,
            openable=True if on_open else None,
            height=height,
            label=pick(label, "gantt.label"),
            **props,
        )
        ids = {t.id for t in items}
        self.on("change", on_change and _spread(on_change), clean=_clean_change(items))
        self.on("open", on_open, clean=lambda data: _known(data, ids))


def _known(data: Any, ids: set[str]) -> str:
    if not isinstance(data, str) or data not in ids:
        raise ValueError("unknown task")
    return data
