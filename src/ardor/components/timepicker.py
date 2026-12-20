"""TimePicker: time field with a scrollable column popover (hour, minute, second)."""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import time
from typing import Any

from ..icons import icon_svg
from ..tree import UNSET, Node, bind
from .markdown import inline_html

type Handler = Callable[..., Any]

_TIME_RE = re.compile(r"^\d{2}:\d{2}(:\d{2})?$")


def _time_text(value: time | None, seconds: bool) -> str:
    """`time` → `HH:MM` (or `HH:MM:SS`) for the JS; `None` → empty."""
    if value is None:
        return ""
    if not isinstance(value, time):
        raise TypeError(f"TimePicker holds a datetime.time or None, got {type(value).__name__}")
    return value.isoformat(timespec="seconds" if seconds else "minutes")


def _time_cleaner(seconds: bool, step: int, lo: time | None, hi: time | None) -> Callable[[Any], time | None]:
    """Cleaner for what comes from the page: `HH:MM[:SS]` text (or empty) → `time` within min/max and the step."""

    def clean(data: Any) -> time | None:
        if data == "":
            return None
        if not isinstance(data, str) or not _TIME_RE.match(data):
            raise ValueError("HH:MM time expected")
        value = time.fromisoformat(data)
        if value.second and not seconds:
            raise ValueError("seconds not enabled")
        if value.minute % step:
            raise ValueError(f"minute not on the step of {step}")
        if (lo and value < lo) or (hi and value > hi):
            raise ValueError("hour outside min/max")
        return value

    return clean


class TimePicker(Node):
    """Time (`datetime.time` or `None`): a field where `hh:mm` is typed and a button that opens hour and minute columns.

    `TimePicker(Agenda.start, step=15, min=time(8), max=time(18))`. `seconds=True` adds the seconds column;
    `hour12=True` shows 12 h with AM/PM (typing without AM/PM means 24 h); `step=` is the minute step.
    Arrows change the column value, Tab switches column, Enter confirms and Esc closes. `clearable=True` adds a ×.
    A time outside `min`/`max` or off the step is rejected, typed or not.
    """

    kind = "timepicker"

    def __init__(
        self,
        target: Any = None,
        *,
        hour12: bool = False,
        seconds: bool = False,
        step: int = 1,
        min: time | None = None,
        max: time | None = None,
        label: str | None = None,
        description: str | None = None,
        error: str | None = None,
        placeholder: str | None = None,
        clearable: bool = False,
        on_change: Handler | None = None,
        value: Any = UNSET,
        disabled: bool | None = None,
        **props: Any,
    ) -> None:
        if isinstance(step, bool) or not isinstance(step, int) or not 1 <= step <= 30:
            raise ValueError(f"step must be an integer from 1 to 30, got {step!r}")
        if min and max and min > max:
            raise ValueError("min must not be greater than max")
        clean = _time_cleaner(seconds, step, min, max)
        current, setter = bind(target, kind="TimePicker")
        super().__init__(
            value=_time_text(current, seconds),
            hour12=True if hour12 else None,
            seconds=True if seconds else None,
            step=step if step > 1 else None,
            min=_time_text(min, seconds) or None,
            max=_time_text(max, seconds) or None,
            label=label,
            description=description,
            description_html=inline_html(description),
            error=error,
            placeholder=placeholder,
            clearable=True if clearable else None,
            clock_icon=icon_svg("clock"),
            disabled=disabled,
            **props,
        )
        self.on("change", on_change or setter, value, clean=clean)  # with on_change too: a valid `time` arrives
