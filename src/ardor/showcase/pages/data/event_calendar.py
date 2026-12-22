"""The EventCalendar page."""

from __future__ import annotations

from ardor import Dialog, EventCalendar, Text

from ...components import demo, page
from ...registry import docs
from .database_samples import EVENTS
from .state import DatabaseState


def calendar_month(s):
    db = s.database
    yield EventCalendar(
        db.events,
        on_move=DatabaseState.move,
        on_open=DatabaseState.show,
        on_create=DatabaseState.create,
        label="Month",
        key="cal-month",
    )
    yield Text(db.last, muted=True, size="sm")
    if db.event:
        with Dialog(
            open=DatabaseState.event_open, title=db.event.title, description="The event, opened with `on_open`."
        ):
            yield Text(f"Starts: {db.event.start:%a %d %b %Y}")
            if db.event.end:
                yield Text(f"Ends: {db.event.end:%a %d %b %Y}")
            yield Text(f"Color: {db.event.color or 'default'}")


def calendar_week(s):
    yield EventCalendar(
        s.database.week, view="week", first_day=1, on_move=DatabaseState.move_week, label="Week", key="cal-week"
    )


def calendar_readonly(s):
    yield EventCalendar(EVENTS[:6], max_events=2, label="Read-only calendar", key="cal-readonly")


@docs("data", "EventCalendar")
def event_calendar(s):
    yield page(
        "EventCalendar",
        "A month or a week of days with events. Drag an event to another day, click one to open it, click an "
        "empty day to add one. The Calendar date picker is another component.",
        demo(
            calendar_month,
            "Month",
            "Drag an event to another day (or focus it and press Alt+arrows). Click an event for `on_open` and a "
            "day for `on_create`. A day with more than `max_events` shows `+N more`, which opens a popover with every "
            "event of that day (Enter or Space opens it, Esc closes it and the focus goes back). "
            "Arrows move between days, PageUp and PageDown change the month, "
            "Enter opens the first event of the day or adds one.",
            width=56,
        ),
        demo(
            calendar_week,
            "Week",
            '`view="week"` starts on the week; Month and Week switch in the page. '
            "`first_day=1` starts the week on Monday.",
            width=56,
        ),
        demo(calendar_readonly, "Read only", "Without handlers events do not move and days do not add.", width=56),
        props={
            "events": "Tuple of `CalendarEvent(id, title, start, end=None, color=None)`; dates or datetimes.",
            "view": "`month` or `week`, the one it starts in.",
            "day": "The day it starts on (default today).",
            "first_day": "0 starts the week on Sunday, 1 on Monday.",
            "today": 'The day "today" is, a `datetime.date` (default: the browser clock).',
            "max_events": "Events a month day shows before `+N more`, which opens a popover with all of them.",
            "on_move": "Handler `(state, move)`: an `EventMove` (`event`, `start`); `move.apply(events)` writes it.",
            "on_open": "Handler `(state, event)` for a click or Enter on an event.",
            "on_create": "Handler `(state, day)` for a click or Enter on an empty day.",
            "label": "Calendar name for screen readers.",
        },
        also=("CalendarEvent", "EventMove"),
    )
