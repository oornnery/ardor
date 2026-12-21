"""Sorting the records of a `DataView` by one or several fields: stable, empty values last, numbers as numbers and
dates as dates."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import date, datetime
from typing import Any

from .dataview_formula import is_number
from .dataview_records import Record

type SortKey = tuple[str, str]

ASC, DESC = "asc", "desc"
MAX_SORTS = 5  # sort keys a query may hold


def normalize_sort(sort: Any, desc: bool = False) -> tuple[SortKey, ...]:
    """`sort` as `((field, "asc" | "desc"), ...)`. It may be one field name (`desc` says the direction: the first
    `DataQuery`), or a sequence of names and `(field, direction)` pairs."""
    if not sort:
        return ()
    if isinstance(sort, str):
        return ((sort, DESC if desc else ASC),)
    keys: list[SortKey] = []
    for item in sort:
        pair = (item, ASC) if isinstance(item, str) else tuple(item) if isinstance(item, (list, tuple)) else ()
        if len(pair) != 2 or not isinstance(pair[0], str) or pair[1] not in (ASC, DESC):
            raise ValueError(f"sort takes (field, {ASC!r} or {DESC!r}) pairs")
        keys.append((pair[0], pair[1]))
    names = [name for name, _ in keys]
    if len(set(names)) != len(names) or len(keys) > MAX_SORTS:
        raise ValueError(f"sort takes up to {MAX_SORTS} different fields")
    return tuple(keys)


def _blank(value: Any) -> bool:
    return value is None or value == "" or value == ()


def _order(value: Any) -> tuple[int, Any]:
    if is_number(value):
        return (0, value)
    if isinstance(value, (date, datetime)):
        return (1, value.isoformat())
    return (2, str(value).casefold())


def sort_records(records: Iterable[Record], keys: Sequence[SortKey]) -> list[Record]:
    """The records ordered by `keys`, the first one the most important. Equal records keep their order."""
    out = list(records)
    for name, direction in reversed(keys):
        full = [r for r in out if not _blank(r.values.get(name))]
        empty = [r for r in out if _blank(r.values.get(name))]
        full.sort(key=lambda r: _order(r.values[name]), reverse=direction == DESC)
        out = full + empty
    return out
