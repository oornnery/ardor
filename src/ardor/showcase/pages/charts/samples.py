"""Sample data of the charts pages."""

from __future__ import annotations

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
HALF_YEAR = MONTHS[:6]
WIDE = 36  # rem: a comfortable width for a chart


def picked(mark) -> str:
    """The line under a chart that can be picked: what the last click gave the handler."""
    if mark is None:
        return "Click a mark."
    name = ", ".join(part for part in (mark.label, mark.series) if part)
    return f"Picked {name}: {mark.value:g}"


def chosen(mark) -> tuple[str, int] | None:
    """The `selected=` of a chart that remembers its last pick."""
    return None if mark is None else (mark.series, mark.index)
