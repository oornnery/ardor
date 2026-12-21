"""Editing and storing the filters of a `DataQuery`: changes by path (what the filter builder sends) and the
`query_to_wire` / `filters_from_wire` pair (plain lists and dicts, to keep a filter in JSON or to take one in).

A path is the index of each group on the way down: `()` is the query itself, `(1,)` the second item of the query
(a group), `(1, 0)` the first item of that group.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Any

from .dataview_conditions import check_condition, filter_kind
from .dataview_fields import DataField
from .dataview_query import MAX_FILTER_DEPTH, MAX_FILTERS, DataFilter, DataQuery, FilterGroup, check_filters

type Path = tuple[int, ...]
type Node = DataFilter | FilterGroup


def _rebuild(group: FilterGroup, path: Path, change: Callable[[FilterGroup], FilterGroup]) -> FilterGroup:
    if not path:
        return change(group)
    at = path[0]
    child = group.items[at] if 0 <= at < len(group.items) else None
    if not isinstance(child, FilterGroup):
        raise ValueError("unknown filter group")
    items = list(group.items)
    items[at] = _rebuild(child, path[1:], change)
    return FilterGroup(tuple(items), group.mode)


def edit_group(query: DataQuery, path: Path, change: Callable[[FilterGroup], FilterGroup]) -> DataQuery:
    """The query with `change` applied to the group at `path` (`()`: the query's own filters)."""
    root = _rebuild(query.root, path, change)
    return query.replace(filters=root.items, match=root.mode)


def with_item(group: FilterGroup, at: int | None, node: Node | None) -> FilterGroup:
    """The group with the item at `at` replaced by `node` (`None` removes it); `at=None` appends `node`."""
    items = list(group.items)
    if at is None and node is not None:
        items.append(node)
    elif at is not None and 0 <= at < len(items):
        items[at : at + 1] = [node] if node is not None else []
    else:
        raise ValueError("unknown filter")
    return FilterGroup(tuple(items), group.mode)


def with_mode(group: FilterGroup, mode: Any) -> FilterGroup:
    return FilterGroup(group.items, mode)


# ---------------------------------------------------------------- JSON


def _day(raw: Any) -> date | None:
    if raw is None:
        return None
    if not isinstance(raw, str):
        raise ValueError("a date is an ISO text")
    return date.fromisoformat(raw)


def _value_of(op: str, raw: Any, field: DataField) -> Any:
    if filter_kind(field) == "date" and op not in ("empty", "not_empty") and raw is not None:
        if op == "range":
            return tuple(_day(x) for x in raw) if isinstance(raw, (list, tuple)) else raw
        return _day(raw) if op in ("eq", "lt", "gt", "contains") else raw
    return tuple(raw) if isinstance(raw, list) else raw


def _read(data: Any, by_name: dict[str, DataField], depth: int, count: list[int]) -> Node:
    if not isinstance(data, dict):
        raise ValueError("a filter is an object")
    if "items" in data:
        if depth >= MAX_FILTER_DEPTH or not isinstance(data["items"], list) or set(data) - {"mode", "items"}:
            raise ValueError(f"a group is {{mode, items}}, nested {MAX_FILTER_DEPTH} levels at most")
        items = tuple(_read(i, by_name, depth + 1, count) for i in data["items"])
        return FilterGroup(items, data.get("mode", "and"))
    name = data.get("field")
    count[0] += 1
    if count[0] > MAX_FILTERS or set(data) - {"field", "op", "value"} or name not in by_name:
        raise ValueError("a filter is {field, op, value} on a known field, and a query holds few of them")
    op = data.get("op", "eq")
    flt = DataFilter(name, op, _value_of(op, data.get("value"), by_name[name]))
    check_condition(flt.op, flt.value, by_name[name])
    return flt


def filters_from_wire(data: Any, by_name: dict[str, DataField]) -> FilterGroup:
    """The `{"mode": "and", "items": [{"field", "op", "value"}, {group}...]}` a page or a file holds, as a
    `FilterGroup`. `ValueError` for an unknown field, a condition the field cannot take, a value of the wrong type,
    or a tree deeper than `MAX_FILTER_DEPTH` or larger than `MAX_FILTERS`."""
    node = _read(data, by_name, 1, [0])
    if not isinstance(node, FilterGroup):
        raise ValueError("the filters are a group: {mode, items}")
    return node


def _wire_value(value: Any) -> Any:
    if isinstance(value, date):
        return value.isoformat()
    return [_wire_value(v) for v in value] if isinstance(value, (tuple, list)) else value


def filters_to_wire(group: FilterGroup) -> dict[str, Any]:
    """A `FilterGroup` as plain dicts and lists (dates as ISO text), the form `filters_from_wire` reads."""
    items = [
        filters_to_wire(i)
        if isinstance(i, FilterGroup)
        else {"field": i.field, "op": i.op, "value": _wire_value(i.value)}
        for i in group.items
    ]
    return {"mode": group.mode, "items": items}


def query_with(query: DataQuery, group: FilterGroup, by_name: dict[str, DataField]) -> DataQuery:
    """The query holding `group` as its filters, checked: `ValueError` if it does not fit the fields."""
    new = query.replace(filters=group.items, match=group.mode)
    check_filters(new, by_name)
    return new
