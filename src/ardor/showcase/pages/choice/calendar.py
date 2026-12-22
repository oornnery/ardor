"""The Calendar page."""

from __future__ import annotations

from datetime import date

from ardor import Calendar, Text

from ...components import demo, page
from ...registry import docs
from .dates import dmy
from .state import ChoiceState


def calendar_basic(s):
    yield Calendar(ChoiceState.day)
    yield Text(f"Date: {dmy(s.choice.day)}", muted=True, size="sm")


def calendar_range(s):
    yield Calendar(ChoiceState.window_day, min="2026-12-10", max="2026-12-28")
    yield Text("Only December 10 to 28.", muted=True, size="sm")


def calendar_period(s):
    yield Calendar(ChoiceState.holiday, mode="range")
    start, end = s.choice.holiday
    yield Text(f"From {dmy(start)} to {dmy(end)}", muted=True, size="sm")


def calendar_monday(s):
    yield Calendar(ChoiceState.monday_day, first_day=1)


def calendar_today(s):
    yield Calendar(ChoiceState.day, today=date(2026, 1, 15))
    yield Text('"Today" is January 15, 2026, on any machine.', muted=True, size="sm")


def calendar_disabled(s):
    yield Calendar("2026-12-24", disabled=True)


@docs("choice", "Calendar")
def calendar(s):
    yield page(
        "Calendar",
        "A month calendar. The value is an ISO date (`YYYY-MM-DD`); the arrows move across days; "
        "month and year are in the header.",
        demo(calendar_basic, "Default", "PageUp and PageDown change the month; the change runs only in the browser."),
        demo(calendar_range, "With limits", "`min` and `max` turn off the days outside."),
        demo(
            calendar_period,
            "Range",
            "The first click marks the start, the second the end.",
        ),
        demo(calendar_monday, "Week starting on Monday", "`first_day=1`."),
        demo(calendar_today, "Fixed today", "`today=` replaces the browser clock: the same picture every time."),
        demo(calendar_disabled, "Disabled"),
        props={
            "target": 'A field with the ISO date; with `mode="range"`, the tuple `(start, end)`.',
            "min": "First accepted date.",
            "max": "Last accepted date.",
            "mode": '`"single"` (default) or `"range"`.',
            "first_day": "First day of the week: 0 Sunday (default), 1 Monday.",
            "today": 'The day "today" is, a `datetime.date` (default: the browser clock).',
            "on_change": "Handler that receives the date; replaces the automatic write.",
            "disabled": "Turns the calendar off.",
        },
    )
