"""Reading the rows of a `DataView`: `records` returns, per row, the stored values plus the computed ones (rollups
first, then formulas in dependency order), and every view draws from it. Also `RowChange`, what `on_change` gets."""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable, Sequence
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import date, datetime
from types import MappingProxyType
from typing import Any, NamedTuple

from .dataview_fields import DATE_ROLLUPS, DataField, check_fields, keys_of, row_key
from .dataview_formula import CYCLE, ERR, Err, evaluate, is_number, names_in
from .grid import _field, _with

_NUMBER_TYPES = ("number", "money", "rollup")
MAX_CHAIN = 5  # tables read one through another by rollups of formulas, before the cells show `#CYCLE`
_CHAIN: ContextVar[int] = ContextVar("dataview_chain", default=0)


def _day(value: Any) -> Any:
    return value.date() if isinstance(value, datetime) else value


def rollup(fn: str, values: Iterable[Any]) -> Any:
    """`values` summed up with `fn`; `None` when there is nothing to sum, `ERR` for text where numbers are needed.
    `min`, `max` and their date names `earliest` and `latest` also take dates and give a date."""
    items = [_day(v) for v in values if v not in (None, "")]
    if fn == "list":
        return ", ".join(map(str, items))
    if fn == "count":
        return len(items)
    if not items:
        return None
    if failed := next((v for v in items if isinstance(v, Err)), None):
        return failed  # the cause (`#ERR`, `#CYCLE`) goes on to the cell that rolls it up
    days = all(isinstance(v, date) for v in items)
    if fn in DATE_ROLLUPS:
        return (min if fn == "earliest" else max)(items) if days else ERR
    if days and fn in ("min", "max"):
        return (min if fn == "min" else max)(items)
    if not all(is_number(v) for v in items):
        return ERR
    if fn == "avg":
        return sum(items) / len(items)
    return {"sum": sum, "min": min, "max": max}[fn](items)


def _reverse_index(field: DataField) -> dict[Any, list[Any]]:
    rows, name = field.reverse or ((), "")
    index: dict[Any, list[Any]] = {}
    for row in rows:
        for owner in keys_of(_field(row, name)):
            index.setdefault(owner, []).append(row)
    return index


def _related(f: DataField, by_name: dict[str, DataField]) -> dict[Any, dict[str, Any]] | Err | None:
    """The computed values, by row key, of the related table when the rollup reads one of its formulas or rollups;
    `CYCLE` when the tables read each other too deep; `None` when the rows themselves have the field."""
    spec = f.to_fields
    other = spec if isinstance(spec, Sequence) else spec()
    if f.fn == "count" or not any(o.name == f.field and o.computed for o in other):
        return None
    depth = _CHAIN.get()
    if depth >= MAX_CHAIN:
        return CYCLE
    rows, key = (f.reverse[0], f.to_key) if f.reverse else ((rel := by_name[f.relation]).to, rel.to_key)
    token = _CHAIN.set(depth + 1)
    try:
        return {r.key: r.values for r in records(rows, other, key)}
    finally:
        _CHAIN.reset(token)


def _rollup_value(
    f: DataField, by_name: dict[str, DataField], owner: Any, values: dict[str, Any], rev: Any, related: Any
) -> Any:
    if f.reverse:
        rows = rev.get(owner, [])
    else:
        rel = by_name[f.relation]
        rows = [rel._index[k] for k in keys_of(values.get(f.relation)) if k in rel._index]
    if f.fn == "count":
        return len(rows)
    if related is None:
        return rollup(f.fn, [_field(r, f.field) for r in rows])
    if related is CYCLE:
        return CYCLE
    key = f.to_key if f.reverse else by_name[f.relation].to_key
    return rollup(f.fn, [related.get(row_key(r, key), {}).get(f.field) for r in rows])


def _scalar(value: Any, kind: str) -> Any:
    """A stored value as a formula sees it: a number, a text, a bool, a date or a list (empty numbers are 0, empty
    others "")."""
    if value is None:
        return 0 if kind in _NUMBER_TYPES else False if kind == "checkbox" else ""
    if isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (date, datetime)):
        return value.date() if isinstance(value, datetime) else value
    if isinstance(value, (tuple, list)):
        return tuple(value)
    return str(value)


def _formula_order(formulas: dict[str, DataField]) -> list[str]:
    """The formula names, each after the formulas it uses; the ones in a circle are left out."""
    deps: dict[str, set[str]] = {}
    for name, f in formulas.items():
        try:
            deps[name] = set(names_in(f.formula)) & formulas.keys() if isinstance(f.formula, str) else set()
        except ValueError:
            deps[name] = set()
    order: list[str] = []
    state: dict[str, int] = {}  # 1 while being visited, 2 when done
    failed: set[str] = set()  # in a circle, or using a formula that is

    def visit(name: str) -> bool:
        if state.get(name) == 1:
            return False
        if state.get(name) != 2:
            state[name] = 1
            if all(visit(d) for d in sorted(deps[name])):
                order.append(name)
            else:
                failed.add(name)
            state[name] = 2
        return name not in failed

    for name in formulas:
        visit(name)
    return order


def _formula_value(f: DataField, values: dict[str, Any], kinds: dict[str, Any], today: date | None) -> Any:
    if callable(f.formula):
        try:
            return f.formula(MappingProxyType(values))
        except ValueError, TypeError, ArithmeticError, KeyError:
            return ERR
    try:
        names = names_in(f.formula or "")
    except ValueError:
        return ERR
    bad = next((values[n] for n in names if isinstance(values.get(n), Err)), None)
    if bad is not None:
        return bad
    return evaluate(f.formula or "", {n: _scalar(v, kinds.get(n, "text")) for n, v in values.items()}, today)


class Record(NamedTuple):
    """A row ready to draw: its `key` and every field's `values` (stored ones and computed ones)."""

    key: str | int
    values: dict[str, Any]


def records(
    rows: Iterable[Any], fields: Sequence[DataField], key: str = "id", *, today: date | None = None
) -> list[Record]:
    """Read the rows once: the stored values, then the rollups, then the formulas in dependency order. `today` is
    the day the formula function `today()` gives (default: the real day)."""
    by_name = check_fields(fields)
    kinds = {f.name: f.type for f in fields}
    reverse = {f.name: _reverse_index(f) for f in fields if f.type == "rollup" and f.reverse}
    related = {f.name: _related(f, by_name) for f in fields if f.type == "rollup"}
    formulas = {f.name: f for f in fields if f.type == "formula"}
    order = _formula_order(formulas)
    out: list[Record] = []
    for row in rows:
        owner = row_key(row, key)
        values = {f.name: _field(row, f.name) for f in fields if not f.computed}
        for f in fields:
            if f.type == "rollup":
                values[f.name] = _rollup_value(f, by_name, owner, values, reverse.get(f.name), related[f.name])
        for name in formulas:
            values[name] = CYCLE
        for name in order:
            values[name] = _formula_value(formulas[name], values, kinds, today)
        out.append(Record(owner, values))
    if len({r.key for r in out}) != len(out):
        raise ValueError(f"the `{key}` of the rows must be unique")
    return out


# ---------------------------------------------------------------- a change to write


@dataclass(frozen=True, slots=True)
class RowChange:
    """What `on_change` receives: the row `key`, the `field` and the new `value`, already checked for that field.

    A paste in the table arrives as one change: the first cell stays here and the rest in `more`; `cells` lists all.
    `apply(rows)` returns the rows with the change written (the originals do not change).
    """

    row: str | int
    field: str
    value: Any
    more: tuple[RowChange, ...] = ()

    @property
    def cells(self) -> tuple[RowChange, ...]:
        return (dataclasses.replace(self, more=()), *self.more)

    def apply(self, rows: Iterable[Any], key: str = "id") -> tuple[Any, ...]:
        out = []
        for row in rows:
            for cell in self.cells:
                if _field(row, key) == cell.row:
                    row = _with(row, cell.field, cell.value)
            out.append(row)
        return tuple(out)
