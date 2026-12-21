"""The conditions of a `DataView` filter: which ones fit each kind of field, how a value is checked, and the test
(`predicate`) a condition turns into. A kind groups the field types: `money`, a numeric rollup and a formula with a
`format` filter as `number`.
"""

from __future__ import annotations

import math
import operator
from collections.abc import Callable, Iterable
from typing import Any

from .dataview_dates import COUNTED, MAX_DAYS, PERIODS, RELATIVE, SPANS, Clock, day_of
from .dataview_fields import DataField, keys_of
from .dataview_formula import is_number

MAX_SEARCH = 200  # characters of the search text and of a filter text

_TEXT = ("eq", "ne", "contains", "not_contains", "starts", "ends", "empty", "not_empty")
_NUMBER = ("eq", "ne", "lt", "le", "gt", "ge", "range", "empty", "not_empty")
_PICK = ("any_of", "none_of", "empty", "not_empty")
CONDITIONS: dict[str, tuple[str, ...]] = {
    "text": _TEXT,
    "number": _NUMBER,
    "date": ("eq", "lt", "gt", "range", "empty", "not_empty", *RELATIVE),
    "select": _PICK,
    "multiselect": _PICK,
    "checkbox": ("checked", "unchecked"),
    "relation": ("contains", "empty", "not_empty"),
    "computed": (*_TEXT, *_NUMBER[2:7]),  # a formula with no `format`: its cells decide
}
# kept from the first `DataQuery`: still valid, not offered by the filter builder
LEGACY: dict[str, tuple[str, ...]] = {
    "number": ("contains",),
    "date": ("contains",),
    "select": ("eq", "contains"),
    "multiselect": ("eq", "contains"),
    "checkbox": ("eq",),
    "relation": ("eq",),
}
ALL_OPS = tuple(dict.fromkeys(op for ops in (*CONDITIONS.values(), *LEGACY.values()) for op in ops))
NO_VALUE = ("empty", "not_empty", "checked", "unchecked", *PERIODS, *SPANS)
_LABELS = {
    "eq": "is",
    "ne": "is not",
    "contains": "contains",
    "not_contains": "does not contain",
    "starts": "starts with",
    "ends": "ends with",
    "empty": "is empty",
    "not_empty": "is not empty",
    "any_of": "is any of",
    "none_of": "is none of",
    "checked": "is checked",
    "unchecked": "is unchecked",
    "range": "is between",
    "last_days": "last N days",
    "next_days": "next N days",
    **{op: "is " + op.replace("_", " ") for op in (*PERIODS, *SPANS)},
}
_FIRST = {
    "text": "contains",
    "select": "any_of",
    "multiselect": "any_of",
    "checkbox": "checked",
    "relation": "contains",
}
_SIGNS = {"eq": "=", "ne": "≠", "lt": "<", "le": "≤", "gt": ">", "ge": "≥", "range": "between"}
_BEFORE_AFTER = {"eq": "is", "lt": "is before", "gt": "is after"}

type Test = Callable[[Any], bool]


def filter_kind(field: DataField) -> str:
    """How a field is filtered: its type, with the numbers (`money`, numeric rollups and formulas) as `number`."""
    if field.type == "money":
        return "number"
    if field.type == "rollup":
        return "text" if field.fn == "list" else "number"
    if field.type == "formula":
        return "number" if field.format else "computed"
    return field.type


def label(op: str, kind: str) -> str:
    if kind == "number" and op in _SIGNS:
        return _SIGNS[op]
    return _BEFORE_AFTER.get(op, _LABELS.get(op, op)) if kind == "date" else _LABELS.get(op, op)


def effective_kind(field: DataField, values: Iterable[Any] = ()) -> str:
    """`filter_kind`, with a formula that has no `format` settled by its cells (`values`): number or text."""
    kind = filter_kind(field)
    if kind != "computed":
        return kind
    return "number" if field.numeric(values) else "text"


def default_op(kind: str) -> str:
    """The condition a new filter row starts with."""
    return _FIRST.get(kind, "eq")


def shape(op: str, kind: str) -> str:
    """The value a condition takes: `none`, `text`, `number`, `count` (days), `pair` (two numbers), `day`, `span`
    (two days), `picks` (several options) or `key` (one relation row)."""
    if op in NO_VALUE:
        return "none"
    if op in COUNTED:
        return "count"
    if op in ("any_of", "none_of"):
        return "picks"
    if kind == "relation":
        return "key"
    if kind == "date":
        return "span" if op == "range" else "day"
    if kind == "number":
        return "pair" if op == "range" else "number"
    return "text"


def incomplete(op: str, arg: Any) -> bool:
    """A condition that still lacks its value: it filters nothing, so a row being filled in does not empty the view."""
    return op not in NO_VALUE and (arg is None or arg == () or (op == "range" and arg == (None, None)))


def _finite(value: Any) -> bool:
    return is_number(value) and math.isfinite(value)


def _scalar_ok(value: Any, kind: str, field: DataField) -> bool:
    if value is None:
        return True  # a condition still being filled in: it filters nothing
    match kind:
        case "text":
            return isinstance(value, str) and len(value) <= MAX_SEARCH
        case "number":
            return _finite(value)
        case "computed":
            return _finite(value) or (isinstance(value, str) and len(value) <= MAX_SEARCH)
        case "date":
            return day_of(value) == value
        case "select" | "multiselect":
            return isinstance(value, str) and value in field.options
        case "relation":
            return not isinstance(value, bool) and isinstance(value, (str, int)) and value in field._index
        case _:
            return isinstance(value, bool)


def _value_ok(op: str, value: Any, kind: str, field: DataField) -> bool:
    if op in NO_VALUE:
        return value is None
    if op in ("contains", "not_contains", "starts", "ends"):
        return _scalar_ok(value, "relation" if kind == "relation" else "text", field)
    if op in ("any_of", "none_of"):
        picks = isinstance(value, tuple) and all(_scalar_ok(v, kind, field) and v is not None for v in value)
        return value is None or (picks and len(set(value)) == len(value))
    if op in COUNTED:
        return value is None or (isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= MAX_DAYS)
    if kind == "computed" and op in ("range", "lt", "le", "gt", "ge"):
        kind = "number"  # a text bound would raise against a number cell on every render
    if op == "range":
        return isinstance(value, tuple) and len(value) == 2 and all(_scalar_ok(v, kind, field) for v in value)
    return _scalar_ok(value, kind, field)


def check_condition(op: str, value: Any, field: DataField) -> None:
    """`ValueError` unless `op` fits the field's kind and `value` is what it takes."""
    kind = filter_kind(field)
    if op not in (*CONDITIONS[kind], *LEGACY.get(kind, ())):
        raise ValueError(f"cannot filter {field.name!r} ({field.type}) with {op!r}")
    if not _value_ok(op, value, kind, field):
        raise ValueError(f"the value of the {op!r} filter on {field.name!r} does not fit")


# ---------------------------------------------------------------- the test of one condition


def _blank(value: Any) -> bool:
    return value is None or value == "" or value == ()


def _ordered(op: str, arg: Any) -> Test:
    compare = {"lt": operator.lt, "le": operator.le, "gt": operator.gt, "ge": operator.ge}[op]
    if is_number(arg):
        return lambda v: is_number(v) and compare(v, arg)
    return lambda v: (d := day_of(v)) is not None and compare(d, arg)


def _between(arg: tuple[Any, Any]) -> Test:
    low, high = arg

    def within(value: Any) -> bool:
        value = day_of(value) or value
        if value is None or isinstance(value, bool) or not (is_number(value) or day_of(value)):
            return False
        return (low is None or value >= low) and (high is None or value <= high)

    return within


def _equal(arg: Any, kind: str, field: DataField) -> Test:
    if kind in ("multiselect", "relation"):
        return lambda v: arg in keys_of(v)
    if kind == "checkbox":
        return lambda v: bool(v) == arg
    if kind == "date":
        return lambda v: day_of(v) == arg
    if isinstance(arg, str):
        folded = arg.casefold()
        return lambda v: field.show(v).casefold() == folded
    return lambda v: v == arg


def _contains(arg: Any, op: str, kind: str, field: DataField) -> Test:
    if kind == "relation":
        return lambda v: arg in keys_of(v)
    needle = str(arg).casefold()
    if op == "starts":
        return lambda v: field.show(v).casefold().startswith(needle)
    if op == "ends":
        return lambda v: field.show(v).casefold().endswith(needle)
    return lambda v: needle in field.show(v).casefold()


def _any_of(picks: tuple[Any, ...], kind: str) -> Test:
    if kind == "multiselect":
        return lambda v: any(k in picks for k in keys_of(v))
    return lambda v: v in picks


def predicate(op: str, arg: Any, field: DataField, clock: Clock) -> Test:
    """The test (value -> bool) of a condition that is not `incomplete`."""
    kind = filter_kind(field)
    if op == "empty":
        return _blank
    if op == "not_empty":
        return lambda v: not _blank(v)
    if op in ("checked", "unchecked"):
        return lambda v: bool(v) == (op == "checked")
    if op in RELATIVE:
        low, high = clock.range(op, arg)
        return lambda v: (d := day_of(v)) is not None and low <= d <= high
    return _with_value(op, arg, kind, field)


def _with_value(op: str, arg: Any, kind: str, field: DataField) -> Test:
    if op in ("lt", "le", "gt", "ge"):
        return _ordered(op, arg)
    if op == "range":
        return _between(arg)
    if op in ("any_of", "none_of"):
        test = _any_of(arg, kind)
        return test if op == "any_of" else lambda v: not test(v)
    if op in ("eq", "ne"):
        same = _equal(arg, kind, field)
        return same if op == "eq" else lambda v: not same(v)
    if op == "not_contains":
        has = _contains(arg, "contains", kind, field)
        return lambda v: not has(v)
    return _contains(arg, op, kind, field)
