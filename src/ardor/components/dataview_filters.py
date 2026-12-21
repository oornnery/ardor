"""The "Filter" popover of a `DataView`: one control per filterable field, each one writing a new `DataQuery`."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Any

from ..tree import Node
from .dataview_fields import DataField
from .dataview_query import MAX_SEARCH, DataFilter, DataQuery
from .form import Button, Input
from .layout import Column
from .overlay import Popover
from .pickers import DatePicker, Select

type Handler = Callable[..., Any]

FILTERABLE = ("text", "select", "multiselect", "relation", "checkbox", "date")
_YES_NO = (("", "Any"), ("yes", "Yes"), ("no", "No"))


def _choice(q: DataQuery, field: DataField, raw: Any) -> DataQuery:
    allowed = [value for value, _ in field.choices()]
    if raw == "":
        return q.with_filter(field.name, None)
    if isinstance(raw, bool) or not isinstance(raw, (str, int)) or raw not in allowed:
        raise ValueError(f"{raw!r} is not a choice of {field.name!r}")
    return q.with_filter(field.name, DataFilter(field.name, "eq", raw))


def _yes_no(q: DataQuery, field: DataField, raw: Any) -> DataQuery:
    if raw not in ("", "yes", "no"):
        raise ValueError("invalid checkbox filter")
    return q.with_filter(field.name, DataFilter(field.name, "eq", raw == "yes") if raw else None)


def _contains(q: DataQuery, field: DataField, raw: Any) -> DataQuery:
    if not isinstance(raw, str) or len(raw) > MAX_SEARCH:
        raise ValueError("invalid filter text")
    return q.with_filter(field.name, DataFilter(field.name, "contains", raw) if raw else None)


def _day(raw: Any) -> date | None:
    if raw == "":
        return None
    if not isinstance(raw, str):
        raise ValueError("invalid date")
    return date.fromisoformat(raw)


def _between(q: DataQuery, field: DataField, raw: Any) -> DataQuery:
    if not isinstance(raw, (list, tuple)) or len(raw) != 2:
        raise ValueError("a (start, end) range was expected")
    low, high = _day(raw[0]), _day(raw[1])
    return q.with_filter(field.name, DataFilter(field.name, "range", (low, high)) if low or high else None)


def _control(q: DataQuery, field: DataField, write: Handler) -> Node:
    current = q.filter_for(field.name)
    key = f"dv-filter-{field.name}"
    if field.type == "text":
        node: Node = Input(current.value if current else "", label=field.title, debounce=250, key=key)
        clean = _contains
    elif field.type == "date":
        low, high = current.value if current else (None, None)
        value = (low.isoformat() if low else "", high.isoformat() if high else "")
        node = DatePicker(value, mode="range", label=f"{field.title} between", key=key)
        clean = _between
    elif field.type == "checkbox":
        picked = "" if current is None else ("yes" if current.value else "no")
        node, clean = Select(picked, _YES_NO, size="sm", label=field.title, key=key), _yes_no
    else:
        options = [("", "Any"), *field.choices()]
        node, clean = Select(current.value if current else "", options, size="sm", label=field.title, key=key), _choice
    return node.on("change", write, clean=lambda raw: clean(q, field, raw))


def filter_popover(q: DataQuery, by_name: dict[str, DataField], write: Handler) -> Node:
    """The button and the panel with a control for every field that can be filtered."""
    controls = [_control(q, f, write) for f in by_name.values() if f.type in FILTERABLE and not f.hidden]
    clear = Button("Clear filters", variant="ghost", size="sm", disabled=not q.filters or None, key="dv-clear")
    clear.on("click", write, value=q.replace(filters=()))
    count = len(q.filters)
    return Popover(
        Column(*controls, clear, gap=3, width="17rem"),
        trigger_text=f"Filter · {count}" if count else "Filter",
        trigger_icon="list-filter",
        variant="outline",
        size="sm",
        key="dv-filter",
    )
