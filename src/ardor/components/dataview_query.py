"""What a `DataView` shows of its rows: search, filters, sort and groups, as plain functions over `Record`s.

`shown(records, by_name, query)` is the one result that every view draws, so a filter keeps the same rows in the
table, the board, the list, the gallery and the calendar.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Literal

from .dataview_fields import DataField, keys_of
from .dataview_formula import is_number
from .dataview_records import Record

type Op = Literal["eq", "contains", "range"]

MAX_SEARCH = 200  # characters of the search text
_OPS = ("eq", "contains", "range")


@dataclass(frozen=True, slots=True)
class DataFilter:
    """One condition on a field. `eq`: the value is (or, for several values, holds) `value`; a checkbox takes a bool.
    `contains`: the text holds `value`, ignoring case. `range`: the value is within `(low, high)`, either may be
    `None` (dates or numbers)."""

    field: str
    op: Op = "eq"
    value: Any = None

    def __post_init__(self) -> None:
        if self.op not in _OPS:
            raise ValueError(f"unknown filter op {self.op!r}; use {', '.join(_OPS)}")
        if self.op == "range" and not (isinstance(self.value, tuple) and len(self.value) == 2):
            raise ValueError("a range filter takes a (low, high) tuple")


@dataclass(frozen=True, slots=True)
class DataQuery:
    """What a `DataView` shows: the `search` text, the `filters` (all must hold), the `sort` field (`desc` for
    descending) and the `group` field of the board and list views (empty: the view's own `group_by`). Keep it in the
    state and hand it to `DataView(query=...)`."""

    search: str = ""
    filters: tuple[DataFilter, ...] = ()
    sort: str = ""
    desc: bool = False
    group: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "filters", tuple(self.filters))
        if len(self.search) > MAX_SEARCH:
            raise ValueError("search text too long")

    def replace(self, **changes: Any) -> DataQuery:
        return dataclasses.replace(self, **changes)

    def filter_for(self, field: str, op: str | None = None) -> DataFilter | None:
        return next((f for f in self.filters if f.field == field and op in (None, f.op)), None)

    def with_filter(self, field: str, new: DataFilter | None) -> DataQuery:
        """The query with the filter of `field` replaced by `new` (`None` removes it)."""
        kept = tuple(f for f in self.filters if f.field != field)
        return self.replace(filters=(*kept, new) if new else kept)


def _hit(f: DataFilter, field: DataField, value: Any) -> bool:
    if f.op == "contains":
        return str(f.value).casefold() in field.show(value).casefold()
    if f.op == "range":
        low, high = f.value
        if value is None or isinstance(value, bool) or (not isinstance(value, date) and not is_number(value)):
            return False
        value = value.date() if isinstance(value, datetime) else value
        return (low is None or value >= low) and (high is None or value <= high)
    if field.type in ("multiselect", "relation"):
        return f.value in keys_of(value)
    if field.type == "checkbox":
        return bool(value) == f.value
    return value == f.value


def check_query(query: DataQuery, by_name: dict[str, DataField], groupable: Iterable[str] = ()) -> None:
    """`ValueError` if the query names a field that does not exist or cannot be used that way."""
    for name in (*(f.field for f in query.filters), query.sort):
        if name and name not in by_name:
            raise ValueError(f"the query uses an unknown field {name!r}")
    if query.group and query.group not in groupable:
        raise ValueError(f"cannot group by {query.group!r}")


def _sort_key(value: Any) -> tuple[int, Any]:
    if is_number(value):
        return (0, value)
    if isinstance(value, (date, datetime)):
        return (1, value.isoformat())
    return (2, str(value).casefold())


def shown(records: Sequence[Record], by_name: dict[str, DataField], query: DataQuery) -> list[Record]:
    """The records that pass the search and the filters, sorted by the query."""
    needle = query.search.casefold()
    out = [
        r
        for r in records
        if all(_hit(f, by_name[f.field], r.values.get(f.field)) for f in query.filters)
        and (not needle or any(needle in by_name[n].show(v).casefold() for n, v in r.values.items()))
    ]
    if query.sort:
        full: list[Record] = []
        empty: list[Record] = []
        for r in out:
            (empty if r.values.get(query.sort) in (None, "") else full).append(r)
        full.sort(key=lambda r: _sort_key(r.values[query.sort]), reverse=query.desc)
        out = full + empty
    return out


def group_records(
    records: Sequence[Record], field: DataField, *, always: bool = False
) -> list[tuple[Any, str, list[Record]]]:
    """`(value, label, records)` per option of the field, in its order, then the records with no value (`None`):
    that group only when it has records, or always with `always=True` (a board needs it to clear a value)."""
    groups = [
        (value, label, [r for r in records if r.values.get(field.name) == value]) for value, label in field.choices()
    ]
    rest = [r for r in records if r.values.get(field.name) in (None, "")]
    return [*groups, (None, "No " + field.title.lower(), rest)] if rest or always else groups
