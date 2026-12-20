"""TimePicker: a time field with hour, minute and second columns."""

from __future__ import annotations

from datetime import time

from ardor import State, Text, TimePicker

from ..kit import demo, page
from ..registry import docs


class TimeState(State):
    start: time | None = time(9, 30)
    meeting: time | None = None
    alarm: time | None = time(18, 45)
    stopwatch: time | None = time(0, 1, 30)
    shift: time | None = None
    clearable: time | None = time(12, 0)


def shown(value: time | None) -> str:
    return value.strftime("%H:%M:%S") if value else "none"


def timepicker_basic(s):
    yield TimePicker(TimeState.start, label="Start", placeholder="Pick a time")
    yield Text(f"Time: {shown(s.timepicker.start)}", muted=True, size="sm")


def timepicker_step(s):
    yield TimePicker(
        TimeState.meeting,
        label="Meeting",
        step=15,
        min=time(8),
        max=time(18),
        description="08:00 to 18:00, every 15 min.",
    )


def timepicker_12h(s):
    yield TimePicker(TimeState.alarm, label="Alarm", hour12=True)
    yield Text(f"In 24 h: {shown(s.timepicker.alarm)}", muted=True, size="sm")


def timepicker_seconds(s):
    yield TimePicker(TimeState.stopwatch, label="Time", seconds=True)


def timepicker_error(s):
    late = s.timepicker.shift is not None and s.timepicker.shift.hour >= 22
    yield TimePicker(TimeState.shift, label="Shift", error="After 22:00 only with approval." if late else None)


def timepicker_clearable(s):
    yield TimePicker(TimeState.clearable, label="Lunch", clearable=True)


def timepicker_disabled(s):
    yield TimePicker(time(7, 0), label="Opening", disabled=True)


@docs("choice", "TimePicker")
def time_picker(s):
    yield page(
        "TimePicker",
        "A field to type `hh:mm` and a button that opens scrolling hour and minute columns in a popover.",
        demo(
            timepicker_basic,
            "Default",
            "Type the time or pick from the columns; the state holds a `datetime.time`.",
            width=20,
        ),
        demo(
            timepicker_step,
            "Step and limits",
            "Arrows change the value, Tab moves between columns, Enter confirms.",
            width=20,
        ),
        demo(timepicker_12h, "12 hours", "Typed text takes no AM/PM; the 24 h clock applies.", width=20),
        demo(timepicker_seconds, "With seconds", width=20),
        demo(timepicker_error, "With error", "The error comes from the view; pick a time from 22:00 on.", width=20),
        demo(timepicker_clearable, "With clear button", width=20),
        demo(timepicker_disabled, "Disabled", width=20),
        props={
            "target": "A `time | None` field of the state.",
            "hour12": "Shows 12 h with AM/PM (default 24 h).",
            "seconds": "Adds the seconds column.",
            "step": "Minute step, 1 to 30 (default 1).",
            "min": "Earliest time accepted (`datetime.time`).",
            "max": "Latest time accepted (`datetime.time`).",
            "label": "Label above the field.",
            "description": "Hint below.",
            "error": "Error message.",
            "placeholder": "Text shown when there is no time.",
            "clearable": "Shows a × that clears the time.",
            "on_change": "Handler that receives the `datetime.time` (or `None`); replaces the automatic write.",
            "disabled": "Turns the field off.",
        },
    )
