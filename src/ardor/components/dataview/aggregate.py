"""Adding up the rows of a `DataView` for a chart: `aggregate_records` groups records by a field (dates by day, week,
month or year), optionally splits them by a second field, and sums, averages, counts, or takes the lowest or
highest of a number field. Nothing here draws.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from datetime import date, datetime, timedelta
from typing import Any, NamedTuple

from ...l10n import format_date, t
from .fields import DataField, check_fields, keys_of
from .formula import is_number
from .records import Record
from .spec import AGGS, BUCKETS, COUNT, NUMERIC

MAX_CELLS = 400  # categories on the x axis: more than this and the chart would be unreadable, so the rest is cut
PICKS = ("select", "multiselect", "relation")


class Category(NamedTuple):
    """One category: `key` is the value rows have (the first day of a date bucket, an option, a row key, `None` for
    no value) and `label` the text to show."""

    key: Any
    label: str


class Aggregation(NamedTuple):
    """The result: the `x` categories, the `series` (one empty `Category` when there is no series field) and `values`,
    one tuple of numbers per series, one number per category."""

    x: tuple[Category, ...]
    series: tuple[Category, ...]
    values: tuple[tuple[float, ...], ...]


def bucket_start(day: date, bucket: str, week_start: int = 0) -> date:
    """The first day of the day, week (from `week_start`, 0 Monday ... 6 Sunday), month or year that holds `day`."""
    if bucket == "week":
        return day - timedelta(days=(day.weekday() - week_start) % 7)
    if bucket == "month":
        return day.replace(day=1)
    return day.replace(month=1, day=1) if bucket == "year" else day


def bucket_next(day: date, bucket: str) -> date:
    """The first day of the bucket after the one that starts on `day`."""
    if bucket == "day":
        return day + timedelta(days=1)
    if bucket == "week":
        return day + timedelta(days=7)
    if bucket == "month":
        return (day.replace(day=28) + timedelta(days=4)).replace(day=1)
    return day.replace(year=day.year + 1)


def bucket_end(day: date, bucket: str) -> date:
    """The last day of the bucket that starts on `day`."""
    return bucket_next(day, bucket) - timedelta(days=1)


def _day(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    return value if isinstance(value, date) else None


def _keys(field: DataField, value: Any, bucket: str, week_start: int) -> list[Any]:
    """The categories one row falls in (a multiselect or a many relation: each of its values)."""
    if field.type == "date":
        day = _day(value)
        return [bucket_start(day, bucket, week_start) if day else None]
    if field.type == "checkbox":
        return [bool(value)]
    if field.type == "multiselect" or (field.type == "relation" and field.many):
        return list(keys_of(value)) or [None]
    return [None if value in (None, "") else value]


def label_of(field: DataField, key: Any, bucket: str) -> str:
    """The text of one category: its option, row title, number, or the date bucket in the locale's words."""
    if key is None:
        return t("dataview.empty_value")
    if field.type == "date":
        return (
            str(key.year)
            if bucket == "year"
            else format_date(key, style="month_year" if bucket == "month" else "short")
        )
    return field.show(key) if field.type != "text" else str(key)


def _ordered(field: DataField, keys: Iterable[Any], bucket: str) -> list[Any]:
    found = set(keys)
    blank = [None] if None in found else []
    present = [k for k in found if k is not None]
    if field.type in PICKS:
        rank = {k: i for i, (k, _) in enumerate(field.choices())}
        present.sort(key=lambda k: rank.get(k, len(rank)))
    else:
        try:
            present.sort()
        except TypeError:  # a formula that gives numbers for some rows and text for others
            present.sort(key=str)
    if field.type == "date" and present:
        full, day = [], present[0]
        while day <= present[-1] and len(full) < MAX_CELLS:
            full.append(day)
            day = bucket_next(day, bucket)
        present = full if day > present[-1] else present  # too long to fill the gaps: keep the days that have rows
    return [*present, *blank]


def _number(value: Any) -> float | None:
    return float(value) if is_number(value) and value == value and abs(value) != float("inf") else None


def _reduce(agg: str, numbers: list[float], count: int) -> float:
    if agg == "count" or not numbers:
        return float(count if agg == "count" else 0)
    if agg == "avg":
        return sum(numbers) / len(numbers)
    return {"sum": sum, "min": min, "max": max}[agg](numbers)


def _check_request(by_name: Mapping[str, DataField], x: str, y: str, agg: str, series: str | None, bucket: str) -> None:
    for name in (x, series or x, y if y != COUNT else x):
        if name not in by_name:
            raise ValueError(f"aggregate: unknown field {name!r}")
    if agg not in AGGS or bucket not in BUCKETS:
        raise ValueError(f"aggregate: agg is one of {', '.join(AGGS)} and bucket one of {', '.join(BUCKETS)}")
    if y != COUNT and by_name[y].type not in NUMERIC:
        raise ValueError(f"aggregate: {y!r} is not a number field")


def _groups(
    records: Sequence[Record],
    xf: DataField,
    sf: DataField | None,
    x: str,
    y: str,
    series: str | None,
    bucket: str,
    week_start: int,
) -> dict[tuple[Any, Any], list[Any]]:
    """The raw `y` values of each `(series, x)` category pair."""
    groups: dict[tuple[Any, Any], list[Any]] = defaultdict(list)
    for rec in records:
        for sk in _keys(sf, rec.values.get(series), bucket, week_start) if sf and series else [None]:
            for xk in _keys(xf, rec.values.get(x), bucket, week_start):
                groups[sk, xk].append(None if y == COUNT else rec.values.get(y))
    return groups


def aggregate_records(
    records: Sequence[Record],
    fields: Sequence[DataField] | Mapping[str, DataField],
    x: str,
    y: str,
    agg: str,
    series: str | None = None,
    *,
    bucket: str = "month",
    week_start: int = 0,
) -> Aggregation:
    """Group `records` by the `x` field (and `series`, when given) and reduce the `y` field of each group with `agg`.

    `y` is a number field (`number`, `money`, or a rollup or formula that gives numbers) or `"count"`, which counts
    rows whatever `agg` is. `agg` is `sum`, `avg`, `min`, `max` or `count` (rows whose `y` is not empty). Text or
    empty `y` values are left out of a sum; a group with nothing to add up gives 0. A date `x` or `series` groups
    by `bucket` (`day`, `week`, `month` or `year`), with the buckets between the first and the last all present;
    `week_start` is the weekday a week begins on (0 Monday ... 6 Sunday).
    `ValueError` for a name that is not a field, a `y` that is not a number field, or an unknown `agg` or `bucket`.
    """
    by_name = dict(fields) if isinstance(fields, Mapping) else check_fields(fields)
    _check_request(by_name, x, y, agg, series, bucket)
    xf, sf = by_name[x], by_name[series] if series else None
    groups = _groups(records, xf, sf, x, y, series, bucket, week_start)
    xs = _ordered(xf, (k for _, k in groups), bucket)[:MAX_CELLS]
    ss = _ordered(sf, (k for k, _ in groups), bucket) if sf else [None]
    values = tuple(tuple(_cell(groups.get((s, k), []), y, agg) for k in xs) for s in ss)
    return Aggregation(
        tuple(Category(k, label_of(xf, k, bucket)) for k in xs),
        tuple(Category(k, label_of(sf, k, bucket) if sf else "") for k in ss),
        values,
    )


def _cell(ys: list[Any], y: str, agg: str) -> float:
    if y == COUNT:
        return float(len(ys))
    numbers = [n for v in ys if (n := _number(v)) is not None]
    return _reduce(agg, numbers, len(numbers))
