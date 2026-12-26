"""Relative days for the date filters of a `DataView`: `today`, `this_week`, `last_days`... as a range of days.

Pure functions: `today` and the first day of the week are arguments, so a test can fix the calendar.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from ...l10n import current

_DAYS = {"today": 0, "yesterday": -1, "tomorrow": 1}
PERIODS = tuple(_DAYS)
SPANS = tuple(f"{when}_{unit}" for unit in ("week", "month", "year") for when in ("this", "last", "next"))
COUNTED = ("last_days", "next_days")  # their value is a number of days
RELATIVE = (*PERIODS, *SPANS, *COUNTED)
MAX_DAYS = 3650  # largest N of `last_days` and `next_days`
MONDAY = 0
_SHIFT = {"this": 0, "last": -1, "next": 1}


def first_weekday(given: int | None) -> int:
    """The weekday weeks begin on (0 Monday ... 6 Sunday): the one given, else the locale's, else Monday."""
    if given is not None:
        return Clock.of(week_start=given).week_start
    return current().locale.week_start or MONDAY


def day_of(value: object) -> date | None:
    """The calendar day of a date or datetime; `None` for anything else."""
    if isinstance(value, datetime):
        return value.date()
    return value if isinstance(value, date) else None


@dataclass(frozen=True, slots=True)
class Clock:
    """What "today" is and which weekday starts the week (0 Monday ... 6 Sunday)."""

    today: date
    week_start: int = MONDAY

    @classmethod
    def of(cls, today: date | None = None, week_start: int = MONDAY) -> Clock:
        if isinstance(week_start, bool) or not isinstance(week_start, int) or not 0 <= week_start <= 6:
            raise ValueError("week_start is a weekday from 0 (Monday) to 6 (Sunday)")
        return cls(today or date.today(), week_start)

    def range(self, op: str, days: int | None = None) -> tuple[date, date]:
        """The first and the last day (both included) a relative condition covers."""
        if op in PERIODS:
            day = self.today + timedelta(days=_DAYS[op])
            return day, day
        if op in COUNTED:
            if not isinstance(days, int) or not 1 <= days <= MAX_DAYS:
                raise ValueError(f"{op} needs a number of days from 1 to {MAX_DAYS}")
            if op == "last_days":
                return self.today - timedelta(days=days - 1), self.today
            return self.today, self.today + timedelta(days=days - 1)
        when, unit = op.split("_")
        shift = _SHIFT[when]
        if unit == "week":
            first = self.today - timedelta(days=(self.today.weekday() - self.week_start) % 7) + timedelta(weeks=shift)
            return first, first + timedelta(days=6)
        if unit == "month":
            return _month(self.today, shift)
        return date(self.today.year + shift, 1, 1), date(self.today.year + shift, 12, 31)


def _month(today: date, shift: int) -> tuple[date, date]:
    year, month = divmod(today.year * 12 + today.month - 1 + shift, 12)
    first = date(year, month + 1, 1)
    nxt_year, nxt_month = divmod(year * 12 + month + 1, 12)
    return first, date(nxt_year, nxt_month + 1, 1) - timedelta(days=1)
