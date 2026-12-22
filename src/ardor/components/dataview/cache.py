"""What a `DataView` keeps between renders: the `Record`s built from the rows and, once a search needs them, the
text of every record. A filter or a search keystroke sends the same rows again, so rebuilding them would be the cost.

Rows are cached only when they are a `tuple`, which is what a `State` holds: a list can change in place under the
same `id`, and a cache keyed on it would serve stale rows, so a list is read again on every render. (A dict inside
the tuple can still be mutated in place; the lib never does, and the `State` rule is to replace rows, not edit them.)
"""

from __future__ import annotations

from collections.abc import Hashable, Sequence
from datetime import date
from typing import Any

from ...l10n.active import current
from .fields import DataField
from .records import Record, records

CACHE_SIZE = 4  # entries kept: the oldest goes first, so a DataView that is gone stops holding its rows


class Cached:
    """The records of one rows-and-fields pair, and (on first use) the folded text of their values for the search."""

    def __init__(self, recs: list[Record], keep: tuple[Any, ...]) -> None:
        self.records = recs
        self.keep = keep  # the rows, so their `id()` is not reused by another object while the entry lives
        self._texts: list[tuple[str, ...]] | None = None

    def texts(self, by_name: dict[str, DataField]) -> list[tuple[str, ...]]:
        if self._texts is None:
            self._texts = [tuple(by_name[n].show(v).casefold() for n, v in r.values.items()) for r in self.records]
        return self._texts


_cache: dict[Hashable, Cached] = {}


def _field_key(f: DataField) -> tuple[Any, ...]:
    """A field by what it holds; the rows of a relation by identity (they are kept in the entry)."""
    parts: list[Any] = []
    for name in DataField.__slots__:
        if name == "_index":
            continue  # built from `to`
        value = getattr(f, name)
        if name == "to":
            value = id(value)
        elif name == "reverse" and value:
            value = (id(value[0]), value[1])
        elif name == "to_fields" and isinstance(value, Sequence):
            value = tuple(map(_field_key, value))
        parts.append(value)
    return tuple(parts)


def _related(fields: Sequence[DataField]) -> list[Any]:
    """The rows other tables contribute (relations and rollups), which the records also depend on."""
    out: list[Any] = []
    for f in fields:
        out += [f.to, f.reverse[0]] if f.reverse else [f.to]
        if isinstance(f.to_fields, Sequence):
            out += _related(f.to_fields)
    return out


def read(rows: Any, fields: Sequence[DataField], key: str) -> Cached:
    """The records of `rows`, from the cache when the same rows (a tuple) and equal fields came before."""
    related = _related(fields)
    if not isinstance(rows, tuple) or not all(isinstance(r, tuple) for r in related):
        return Cached(records(rows, fields, key), ())
    # the day and the locale are inputs too: `today()` in a formula and the shown text depend on them
    ident = (id(rows), key, tuple(map(_field_key, fields)), date.today(), id(current()))
    hit = _cache.pop(ident, None)  # popped and put back last: the least recently used goes first
    if hit is None:
        hit = Cached(records(rows, fields, key), (rows, current(), *related))
        if len(_cache) >= CACHE_SIZE:
            del _cache[next(iter(_cache))]
    _cache[ident] = hit
    return hit
