"""The data engine of `DataView`, for an app that wants the rows without a view: read, search, filter, sort, group,
roll up, add up for a chart (`aggregate_records`), compute formulas, and CSV in and out. Nothing here draws or opens
a window.

`read_records` turns rows into `Record`s with the rollups and formulas computed; `apply_query` is what every view
shows of them. The other names are the pieces: `group_records`, `rollup_values`, `evaluate_formula`,
`records_to_csv`, `csv_to_records`, and `filters_to_wire` / `filters_from_wire` for a filter kept as JSON.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date

from .dataview_aggregate import Aggregation, Category, aggregate_records
from .dataview_csv import csv_to_records, records_to_csv
from .dataview_fields import DataField, check_fields
from .dataview_filter_tree import filters_from_wire, filters_to_wire
from .dataview_formula import evaluate as evaluate_formula
from .dataview_query import DataQuery, check_query, group_records, shown
from .dataview_records import Record
from .dataview_records import records as read_records
from .dataview_records import rollup as rollup_values


def apply_query(
    records: Sequence[Record],
    fields: Sequence[DataField] | Mapping[str, DataField],
    query: DataQuery,
    *,
    today: date | None = None,
    week_start: int = 0,
) -> list[Record]:
    """The records that pass the search and the filters of `query`, sorted by it. `ValueError` if the query does not
    fit the fields. `today` and `week_start` (0 Monday ... 6 Sunday) are what the relative date filters count from."""
    by_name = fields if isinstance(fields, Mapping) else check_fields(fields)
    check_query(query, dict(by_name), by_name)
    return shown(records, dict(by_name), query, today=today, week_start=week_start)


__all__ = [
    "Aggregation",
    "Category",
    "Record",
    "aggregate_records",
    "apply_query",
    "csv_to_records",
    "evaluate_formula",
    "filters_from_wire",
    "filters_to_wire",
    "group_records",
    "read_records",
    "records_to_csv",
    "rollup_values",
]
