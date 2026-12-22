"""What a `DataView` shows of its rows: search, filters, sort and groups, as plain functions over `Record`s.

`shown(records, by_name, query)` is the one result that every view draws, so a filter keeps the same rows in the
table, the board, the list, the gallery and the calendar. Nothing here needs the page or a window.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

from .conditions import ALL_OPS, MAX_SEARCH, check_condition, incomplete, predicate
from .dates import Clock
from .fields import DataField
from .records import Record
from .sort import normalize_sort, sort_records

type Op = Literal[
    "eq",
    "ne",
    "contains",
    "not_contains",
    "starts",
    "ends",
    "empty",
    "not_empty",
    "lt",
    "le",
    "gt",
    "ge",
    "range",
    "any_of",
    "none_of",
    "checked",
    "unchecked",
    "today",
    "yesterday",
    "tomorrow",
    "this_week",
    "last_week",
    "next_week",
    "this_month",
    "last_month",
    "next_month",
    "this_year",
    "last_year",
    "next_year",
    "last_days",
    "next_days",
]
type Mode = Literal["and", "or"]

MAX_FILTER_DEPTH = 3  # levels of groups, the query itself being the first
MAX_FILTERS = 30  # conditions in one query
MODES = ("and", "or")


@dataclass(frozen=True, slots=True)
class DataFilter:
    """One condition on a field: `DataFilter("due", "before", ...)` reads "due is before ...".

    `op` by field kind. Text: `eq`, `ne`, `contains`, `not_contains`, `starts`, `ends`. Number (also `money` and a
    numeric rollup or formula): `eq`, `ne`, `lt`, `le`, `gt`, `ge`, `range` (between `(low, high)`, either may be
    `None`). Date: `eq`, `lt` (before), `gt` (after), `range`, and the relative `today`, `yesterday`, `tomorrow`,
    `this_week`, `last_week`, `next_week`, `this_month`, `last_month`, `next_month`, `this_year`, `last_year`,
    `next_year` (no value), `last_days` and `next_days` (the value is N: N days up to today, or from today). Select
    and multiselect: `any_of` and `none_of` (a tuple of options). Checkbox: `checked`, `unchecked`. Relation:
    `contains` (the value is a row key). Every kind: `empty` and `not_empty`.

    `eq` also still takes a select option, a relation key or a checkbox bool, and `contains` any text. A condition
    with no value yet (`None`) filters nothing.
    """

    field: str
    op: Op = "eq"
    value: Any = None

    def __post_init__(self) -> None:
        if self.op not in ALL_OPS:
            raise ValueError(f"unknown filter op {self.op!r}; use {', '.join(ALL_OPS)}")
        if isinstance(self.value, list):
            object.__setattr__(self, "value", tuple(self.value))
        if self.op == "range" and not (isinstance(self.value, tuple) and len(self.value) == 2):
            raise ValueError("a range filter takes a (low, high) tuple")


@dataclass(frozen=True, slots=True)
class FilterGroup:
    """Conditions and other groups joined with `mode`: `"and"` (all hold) or `"or"` (at least one holds)."""

    items: tuple[DataFilter | FilterGroup, ...] = ()
    mode: Mode = "and"

    def __post_init__(self) -> None:
        object.__setattr__(self, "items", tuple(self.items))
        if self.mode not in MODES or not all(isinstance(i, (DataFilter, FilterGroup)) for i in self.items):
            raise ValueError("a FilterGroup holds DataFilters and FilterGroups, joined with 'and' or 'or'")


@dataclass(frozen=True, slots=True)
class DataQuery:
    """What a `DataView` shows: the `search` text, the `filters`, the `sort` keys and the `group` field.

    `filters` are conditions and `FilterGroup`s, joined with `match` (`"and"`: all hold; `"or"`: one holds); a plain
    tuple of `DataFilter`s is one group that must all hold. `sort` is an ordered list of `(field, "asc" | "desc")`;
    a field name alone is ascending, and the first `DataQuery` form, `sort="due", desc=True`, still works (`desc`
    reads as `False` once it is turned into keys). `group` is the field of the board and list views (empty: the
    view's own `group_by`). Keep it in the state and hand it to `DataView(query=...)`.
    """

    search: str = ""
    filters: tuple[DataFilter | FilterGroup, ...] = ()
    sort: Any = ()
    desc: bool = False
    group: str = ""
    match: Mode = "and"

    def __post_init__(self) -> None:
        object.__setattr__(self, "filters", tuple(self.filters))
        object.__setattr__(self, "sort", normalize_sort(self.sort, self.desc))
        object.__setattr__(self, "desc", False)
        if len(self.search) > MAX_SEARCH:
            raise ValueError("search text too long")
        FilterGroup(self.filters, self.match)  # the same checks as a group

    @property
    def root(self) -> FilterGroup:
        """All the filters as one group."""
        return FilterGroup(self.filters, self.match)

    def replace(self, **changes: Any) -> DataQuery:
        return dataclasses.replace(self, **changes)

    def filter_for(self, field: str, op: str | None = None) -> DataFilter | None:
        return next((f for f in self.leaves(top=True) if f.field == field and op in (None, f.op)), None)

    def with_filter(self, field: str, new: DataFilter | None) -> DataQuery:
        """The query with the condition on `field` (one at the top level) replaced by `new` (`None` removes it)."""
        kept = tuple(f for f in self.filters if not (isinstance(f, DataFilter) and f.field == field))
        return self.replace(filters=(*kept, new) if new else kept)

    def leaves(self, *, top: bool = False) -> Iterator[DataFilter]:
        """The conditions: all of them, or only those at the top level."""
        return _leaves(self.filters, top)


def _leaves(items: Iterable[DataFilter | FilterGroup], top: bool = False) -> Iterator[DataFilter]:
    for item in items:
        if isinstance(item, DataFilter):
            yield item
        elif not top:
            yield from _leaves(item.items)


def _check_items(items: Iterable[DataFilter | FilterGroup], by_name: dict[str, DataField], depth: int) -> None:
    for item in items:
        if isinstance(item, FilterGroup):
            if depth >= MAX_FILTER_DEPTH:
                raise ValueError(f"filter groups go {MAX_FILTER_DEPTH} levels deep at most")
            _check_items(item.items, by_name, depth + 1)
        elif item.field not in by_name:
            raise ValueError(f"the query uses an unknown field {item.field!r}")
        else:
            check_condition(item.op, item.value, by_name[item.field])


def check_filters(query: DataQuery, by_name: dict[str, DataField]) -> None:
    """`ValueError` if a filter names a field that does not exist, uses a condition the field cannot take, holds a
    value of the wrong type, or the filters nest or repeat past `MAX_FILTER_DEPTH` and `MAX_FILTERS`."""
    _check_items(query.filters, by_name, 1)
    if sum(1 for _ in query.leaves()) > MAX_FILTERS:
        raise ValueError(f"a query holds {MAX_FILTERS} filters at most")


def check_query(query: DataQuery, by_name: dict[str, DataField], groupable: Iterable[str] = ()) -> None:
    """`ValueError` if the query names a field that does not exist (in its sort keys or filters), cannot group by its
    `group`, or its filters do not pass `check_filters`."""
    for name, _ in query.sort:
        if name not in by_name:
            raise ValueError(f"the query uses an unknown field {name!r}")
    if query.group and query.group not in groupable:
        raise ValueError(f"cannot group by {query.group!r}")
    check_filters(query, by_name)


type Row = Callable[[dict[str, Any]], bool]


def _compile(node: DataFilter | FilterGroup, by_name: dict[str, DataField], clock: Clock) -> Row | None:
    """The test of a filter over a record's values; `None` for what filters nothing (an empty group, a condition
    with no value yet)."""
    if isinstance(node, DataFilter):
        if incomplete(node.op, node.value):
            return None
        test = predicate(node.op, node.value, by_name[node.field], clock)
        name = node.field
        return lambda values: test(values.get(name))
    parts = [part for item in node.items if (part := _compile(item, by_name, clock)) is not None]
    if len(parts) < 2:
        return parts[0] if parts else None
    if node.mode == "and":
        return lambda values: all(part(values) for part in parts)
    return lambda values: any(part(values) for part in parts)


def shown(
    records: Sequence[Record],
    by_name: dict[str, DataField],
    query: DataQuery,
    *,
    today: date | None = None,
    week_start: int = 0,
    texts: Sequence[tuple[str, ...]] | None = None,
) -> list[Record]:
    """The records that pass the search and the filters, sorted by the query. `today` (default: the real day) and
    `week_start` (0 Monday ... 6 Sunday) are what the relative date filters count from. `texts` is the folded text
    of each record's values, when the caller kept it from an earlier search over the same records."""
    needle = query.search.casefold()
    test = _compile(query.root, by_name, Clock.of(today, week_start))
    found = records
    if needle:
        texts = (
            texts
            if texts is not None
            else [tuple(by_name[n].show(v).casefold() for n, v in r.values.items()) for r in records]
        )
        found = [r for r, text in zip(records, texts, strict=True) if any(needle in s for s in text)]
    return sort_records(found if test is None else [r for r in found if test(r.values)], query.sort)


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
