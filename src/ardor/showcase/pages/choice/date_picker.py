"""The DatePicker page."""

from __future__ import annotations

from ardor import DatePicker, Text

from ...components import demo, page
from ...registry import docs
from .dates import dmy
from .state import ChoiceState


def datepicker_basic(s):
    yield DatePicker(ChoiceState.deadline, label="Delivery deadline", placeholder="Pick a date")
    yield Text(f"Deadline: {dmy(s.choice.deadline)}", muted=True, size="sm")


def datepicker_limits(s):
    yield DatePicker(
        ChoiceState.trip,
        label="Trip date",
        min="2026-12-19",
        max="2027-06-30",
        description="Only from today to June 2027.",
    )


def datepicker_range(s):
    yield DatePicker(ChoiceState.stay, label="Stay", mode="range", first_day=1)
    start, end = s.choice.stay
    yield Text(f"From {dmy(start)} to {dmy(end)}", muted=True, size="sm")


def datepicker_error(s):
    late = bool(s.choice.deadline) and s.choice.deadline < "2026-12-19"
    yield DatePicker(ChoiceState.deadline, label="Deadline", error="The deadline has passed." if late else None)


def datepicker_disabled(s):
    yield DatePicker("2026-12-25", label="Christmas", disabled=True)


@docs("choice", "DatePicker")
def date_picker(s):
    yield page(
        "DatePicker",
        "A field to type `dd/mm/yyyy` and a button that opens the `Calendar` in a popover.",
        demo(datepicker_basic, "Default", "Type the date or pick it on the calendar.", width=20),
        demo(datepicker_limits, "With limits", width=20),
        demo(datepicker_range, "Range", "Type `dd/mm/yyyy - dd/mm/yyyy` or click start and end.", width=22),
        demo(datepicker_error, "With an error", "The error comes from the view; here, a date before today.", width=20),
        demo(datepicker_disabled, "Disabled", width=20),
        props={
            "target": 'A field with the ISO date; with `mode="range"`, the tuple `(start, end)`.',
            "min": "First accepted date.",
            "max": "Last accepted date.",
            "mode": '`"single"` (default) or `"range"`.',
            "first_day": "First day of the week: 0 Sunday (default), 1 Monday.",
            "today": 'The day "today" is, a `datetime.date` (default: the browser clock).',
            "label": "Label above the field.",
            "description": "Hint below.",
            "error": "Error message.",
            "placeholder": "Text of the field with no date.",
            "on_change": "Handler that receives the date; replaces the automatic write.",
            "disabled": "Turns the picker off.",
        },
    )
