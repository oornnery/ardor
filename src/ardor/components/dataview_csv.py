"""CSV in and out for a `DataView`'s rows: `records_to_csv` and `csv_to_records`. Pure, standard library only.

Every cell that starts like a spreadsheet formula would run when the file is opened in Excel or Sheets, so a text
cell that starts with one of `GUARDED` leaves with a `'` in front (`safe=False` turns that off). The `'` is taken
off again when the same text is read back.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable, Sequence
from datetime import date, datetime
from typing import Any

from .dataview_fields import DataField, keys_of
from .dataview_formula import is_number
from .dataview_records import records
from .dataview_spec import ViewSpec

type Problem = tuple[int, str, str]  # (line of the file, field name, what is wrong)

MULTI_SEP = "; "  # between the options of a multiselect and the rows of a relation, in one cell
GUARD = "'"
GUARDED = ("=", "+", "-", "@", "\t", "\r")  # what a cell must not start with, to stay text in a spreadsheet
MAX_CSV_CHARS = 5_000_000  # size of a file `csv_to_records` reads
MAX_CSV_ROWS = 50_000  # data rows it reads
_TRUE = ("true", "yes", "y", "1", "x", "✓")
_FALSE = ("false", "no", "n", "0")


# ---------------------------------------------------------------- out


def _cell(field: DataField, value: Any, safe: bool) -> str:
    if value is None:
        return ""
    if field.type in ("multiselect", "relation"):
        labels = dict(field.choices()) if field.type == "relation" else {}
        text = MULTI_SEP.join(str(labels.get(k, k)) for k in keys_of(value))
        return GUARD + text if safe and _risky(text) else text
    if isinstance(value, bool):
        return "true" if value else "false"
    if is_number(value):
        return str(int(value)) if isinstance(value, float) and value.is_integer() else str(value)
    if isinstance(value, (date, datetime)):
        return (value.date() if isinstance(value, datetime) else value).isoformat()
    text = str(value)
    return GUARD + text if safe and _risky(text) else text


def export_fields(fields: Sequence[DataField], view: ViewSpec | None) -> list[DataField]:
    """The columns of an export: all the fields, or, with a `view`, the ones it shows in the order it has."""
    if view is None:
        return list(fields)
    rank = {name: i for i, name in enumerate(view.order)}
    kept = [f for f in fields if not f.hidden and f.name not in view.hidden]
    return sorted(kept, key=lambda f: rank.get(f.name, len(rank)))


def records_to_csv(
    fields: Sequence[DataField],
    rows: Iterable[Any],
    *,
    view: ViewSpec | None = None,
    key: str = "id",
    safe: bool = True,
) -> str:
    """The rows as CSV text, a header of field titles first. Relations leave as the titles of their rows, several
    options or rows joined with `MULTI_SEP`, and rollups and formulas as the values they compute. With a `view`, the
    fields it hides are left out and the rest follow its `order`. `key` is the row key field (formulas need rows read
    like a `DataView` reads them). `safe` adds the `'` guard to text cells that start like a formula."""
    cols = export_fields(fields, view)
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow([_cell(f, f.title, safe) for f in cols])
    for rec in records(rows, fields, key):
        writer.writerow([_cell(f, rec.values.get(f.name), safe) for f in cols])
    return out.getvalue()


# ---------------------------------------------------------------- in


def _number(text: str) -> int | float | None:
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        raise ValueError(f"{text!r} is not a number") from None


def _day(text: str) -> date | None:
    try:
        return date.fromisoformat(text) if text else None
    except ValueError:
        raise ValueError(f"{text!r} is not a date (use YYYY-MM-DD)") from None


def _risky(text: str) -> bool:
    """Starts like a formula, or like a guarded one (so a text that already has the `'` comes back with it)."""
    return text.startswith(GUARDED) or (text.startswith(GUARD) and text[1:].startswith(GUARDED))


def _unguard(text: str) -> str:
    return text[1:] if text.startswith(GUARD) and text[1:].startswith(GUARDED) else text


def _checkbox(text: str) -> bool:
    word = text.casefold()
    if word and word not in (*_TRUE, *_FALSE):
        raise ValueError(f"{text!r} is not yes or no")
    return word in _TRUE


def _option(field: DataField, text: str) -> str:
    return next((o for o in field.options if o.casefold() == text.casefold()), text)


def _relation(field: DataField, labels: list[str]) -> Any:
    """The key (or keys, for a field that holds several rows) of the rows with these titles, ignoring case."""
    by_label = {label.casefold(): key for key, label in field.choices()}
    keys = tuple(by_label.get(label.casefold(), label) for label in labels)
    return keys if field.many else (keys[0] if keys else None)


def _parse(field: DataField, text: str) -> Any:
    """What a cell holds, as the field stores it; `ValueError` says why it does not fit."""
    if field.type in ("text", "select", "multiselect", "relation"):
        text = _unguard(text)
    parts = [p.strip() for p in text.split(MULTI_SEP.strip()) if p.strip()]
    match field.type:
        case "number" | "money":
            return field.clean(_number(text.strip()))
        case "date":
            return field.clean(_day(text.strip()))
        case "checkbox":
            return field.clean(_checkbox(text.strip()))
        case "select":
            return field.clean(_option(field, text.strip()))
        case "multiselect":
            return field.clean(tuple(_option(field, p) for p in parts))
        case "relation":
            return field.clean(_relation(field, parts))
        case _:
            return field.clean(text)


def _columns(header: list[str], fields: Sequence[DataField]) -> dict[int, DataField]:
    """The field of each header cell that names one (by name or by title, ignoring case); the rest are skipped."""
    names = {}
    for f in fields:
        if f.editable:
            names[f.name.casefold()] = f
            names.setdefault(f.title.casefold(), f)
    found = {i: names[h.strip().casefold()] for i, h in enumerate(header) if h.strip().casefold() in names}
    if len({f.name for f in found.values()}) != len(found):
        raise ValueError("two columns of the file name the same field")
    return found


def csv_to_records(text: str, fields: Sequence[DataField]) -> tuple[list[dict[str, Any]], list[Problem]]:
    """`(rows, problems)` from CSV text. The header names the fields (by name or title); other columns, and the
    rollups and formulas, are skipped. A row with a cell that does not fit its field is left out and one
    `(line, field, message)` is listed for each such cell; nothing raises. A file past `MAX_CSV_CHARS` or
    `MAX_CSV_ROWS` stops with a problem on line 0 or on the line reached."""
    if len(text) > MAX_CSV_CHARS:
        return [], [(0, "", f"the file is larger than {MAX_CSV_CHARS} characters")]
    reader = csv.reader(io.StringIO(text.removeprefix("﻿")))
    rows: list[dict[str, Any]] = []
    problems: list[Problem] = []
    try:
        cols = _columns(next(reader, []), fields)
    except (ValueError, csv.Error) as exc:
        return [], [(1, "", str(exc))]
    while True:
        try:
            cells = next(reader, None)
        except csv.Error as exc:
            problems.append((reader.line_num, "", str(exc)))
            break
        if cells is None or len(rows) >= MAX_CSV_ROWS:
            problems += [(reader.line_num, "", f"more than {MAX_CSV_ROWS} rows")] if cells is not None else []
            break
        if not any(c.strip() for c in cells):
            continue
        row, bad = {}, []
        for i, f in cols.items():
            try:
                row[f.name] = _parse(f, cells[i] if i < len(cells) else "")
            except ValueError as exc:
                bad.append((reader.line_num, f.name, str(exc)))
        problems += bad
        if not bad:
            rows.append(row)
    return rows, problems
