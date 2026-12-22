"""EventCalendar: a month or week of days with events you can drag to another day, open and add to."""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Literal, NamedTuple, get_args

from ..l10n import current, pick
from ..tree import Node
from ._validate import _today
from .content import Tone

type Handler = Callable[..., Any]
type When = date | datetime

TONES = get_args(Tone.__value__)
VIEWS = ("month", "week")
MAX_EVENTS = 5000  # events one calendar holds


@dataclass(frozen=True, slots=True)
class CalendarEvent:
    """An `EventCalendar` event. `id` is unique text; `start` (and `end`, optional) are `datetime.date` for an
    all-day event or `datetime.datetime` for one with a time. An event with an `end` shows on every day up to it.
    `color` is a `Badge` tone (`success`, `warning`...)."""

    id: str
    title: str
    start: When
    end: When | None = None
    color: Tone | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id:
            raise ValueError("an event needs an `id` (non-empty text)")
        if not isinstance(self.start, date) or (self.end is not None and not isinstance(self.end, date)):
            raise ValueError(f"event {self.id!r}: `start` and `end` are dates or datetimes")
        if self.end is not None and (isinstance(self.end, datetime) != isinstance(self.start, datetime)):
            raise ValueError(f"event {self.id!r}: `start` and `end` must be both dates or both datetimes")
        if self.end is not None and self.end < self.start:
            raise ValueError(f"event {self.id!r} ends before it starts")
        if self.color is not None and self.color not in TONES:
            raise ValueError(f"event {self.id!r}: color must be one of {TONES}")

    def to_json(self) -> dict[str, Any]:
        def text(when: When) -> str:
            return when.isoformat(timespec="minutes") if isinstance(when, datetime) else when.isoformat()

        out = {"id": self.id, "title": self.title, "start": text(self.start)}
        if self.end is not None:
            out["end"] = text(self.end)
        if self.color:
            out["color"] = self.color
        return out


class EventMove(NamedTuple):
    """What `on_move` receives: the `event` (as in the data) and its new `start`, already on the day the person
    chose (a timed event keeps its time). `apply(events)` returns the events with it moved, its `end` shifted too."""

    event: CalendarEvent
    start: When

    def apply(self, events: Iterable[CalendarEvent]) -> tuple[CalendarEvent, ...]:
        shift = self.start - self.event.start
        end = None if self.event.end is None else self.event.end + shift
        moved = dataclasses.replace(self.event, start=self.start, end=end)
        return tuple(moved if e.id == moved.id else e for e in events)


def _day(data: Any) -> date:
    if not isinstance(data, str) or len(data) != 10:
        raise ValueError("invalid day")
    return date.fromisoformat(data)


def _clean_move(data: Any, events: dict[str, CalendarEvent]) -> EventMove:
    if not isinstance(data, (list, tuple)) or len(data) != 2 or not isinstance(data[0], str):
        raise ValueError("invalid event move")
    event = events.get(data[0])
    if event is None:
        raise ValueError("unknown event")
    day = _day(data[1])
    if isinstance(event.start, datetime):
        return EventMove(event, datetime.combine(day, event.start.timetz()))
    return EventMove(event, day)


def _clean_open(data: Any, events: dict[str, CalendarEvent]) -> CalendarEvent:
    event = events.get(data) if isinstance(data, str) else None
    if event is None:
        raise ValueError("unknown event")
    return event


class EventCalendar(Node):
    """A month or a week of days with events, like a notes app calendar view.

    `EventCalendar(s.events, on_move=Plan.move, on_open=Plan.open, on_create=Plan.create)`: `events` is a tuple of
    `CalendarEvent(id, title, start, end=None, color=None)`. The previous, next, Today and Month/Week buttons work in
    the page; `view` is the one it starts in and `day` the day it starts on (default today). `today=` fixes the
    day "today" is (default: the browser clock). A day with more than
    `max_events` shows "+N more", which opens the whole day.

    `on_move(state, move)` receives an `EventMove` (`event`, `start`) after an event is dragged to another day (or
    moved with Alt+arrows); the handler writes `move.apply(events)`. `on_open(state, event)` runs on a click or Enter
    on an event, and `on_create(state, day)` on a click or Enter on an empty day (a `datetime.date`). What the page
    sends is checked against `events`; a bad id or date raises `ValueError`.

    Arrows move between days, PageUp and PageDown change the month (or week), Home and End go to the start and the
    end of the week.
    """

    kind = "eventcalendar"

    def __init__(
        self,
        events: Iterable[CalendarEvent],
        *,
        view: Literal["month", "week"] = "month",
        day: date | None = None,
        first_day: int | None = None,
        today: date | None = None,
        max_events: int = 3,
        on_move: Handler | None = None,
        on_open: Handler | None = None,
        on_create: Handler | None = None,
        label: str | None = None,
        **props: Any,
    ) -> None:
        items = tuple(events)
        by_id = {e.id: e for e in items}
        if len(by_id) != len(items) or len(items) > MAX_EVENTS:
            raise ValueError(f"EventCalendar events need unique ids, at most {MAX_EVENTS}")
        if first_day is None:
            first_day = current().locale.first_day
        if view not in VIEWS or first_day not in range(7) or max_events < 1:
            raise ValueError("EventCalendar: view is month or week, first_day 0 (Sunday) to 6, max_events at least 1")
        super().__init__(
            events=[e.to_json() for e in items],
            view=view,
            day=day.isoformat() if day else None,
            first_day=first_day or None,
            today=_today(today),
            max_events=max_events,
            movable=True if on_move else None,
            openable=True if on_open else None,
            creatable=True if on_create else None,
            label=pick(label, "calendar.label"),
            **props,
        )
        self.on("move", on_move, clean=lambda d: _clean_move(d, by_id))
        self.on("open", on_open, clean=lambda d: _clean_open(d, by_id))
        self.on("create", on_create, clean=_day)
