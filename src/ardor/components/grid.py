"""DataGrid: editable grid with typed columns (text, number, checkbox, select, tags, date and link).

The rows live in the app state; each edit from the page reaches Python already validated and converted by the
column type (`GridEdit`), and the handler writes the new rows with `edit.apply(rows)`. The JS only draws and navigates.
"""

from __future__ import annotations

import copy
import dataclasses
import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Literal
from urllib.parse import urlsplit

from ..effects import copy as to_clipboard
from ..effects import deliver, toast
from ..icons import icon_svg
from ..l10n import current, format_date, t
from ..tree import Node, current_builder

type Handler = Callable[..., Any]
type GridType = Literal["text", "number", "checkbox", "select", "multi", "date", "url"]

type GridFormat = Literal["money"]
type GridAlign = Literal["left", "center", "right"]

GRID_TYPES = ("text", "number", "checkbox", "select", "multi", "date", "url")
MAX_EDITS = 2000  # cells in one `edit` event; the page cuts a paste and splits Delete into batches of this size
MAX_TEXT = 10_000  # characters of a text or link cell
MAX_WIDTH = 2000  # px of a column
URL_SCHEMES = frozenset({"http", "https", "mailto"})
WINDOW_ROWS = (
    500  # rows from which a DataGrid draws only the ones in view (`window=None`); Python sends the rest on scroll
)
MAX_SLICE = 500  # rows of one slice the page may ask for
MAX_RANGE = 10_000  # cells one copy, paste or clear over a windowed grid may reach; above it a toast says so
EMPTY = {"text": "", "url": "", "checkbox": False, "multi": ()}  # what clearing a cell leaves, by column type


@dataclass(frozen=True, slots=True)
class GridColumn:
    """`DataGrid` column. `key` is the row field; `type` says how the cell is shown, edited and validated.

    `select` holds one of the `options` (shown as a colored `Badge`) and `multi`, several (as tags);
    `date` holds `datetime.date` (a `datetime` becomes its date); `number`, int or float; `url`, only `http`, `https`
    and `mailto`.
    `required` rejects the empty value; `editable=False` makes the column read-only; `width` is in px.
    `format="money"` (number columns) shows `$1,234.50` (the app's currency and separators); editing still takes the
    plain number. `align` moves the text of a cell (number columns are already on the right).
    """

    key: str
    title: str
    type: GridType = "text"
    options: tuple[str, ...] = ()
    width: int | None = None
    editable: bool = True
    required: bool = False
    format: GridFormat | None = None
    align: GridAlign | None = None

    def __post_init__(self) -> None:
        if self.type not in GRID_TYPES:
            raise ValueError(f"unknown type {self.type!r}; use {', '.join(GRID_TYPES)}")
        object.__setattr__(self, "options", tuple(self.options))
        picks = self.type in ("select", "multi")
        if picks and not self.options:
            raise ValueError(f"column {self.key!r} ({self.type}) needs options")
        if len(set(self.options)) != len(self.options) or not all(isinstance(o, str) and o for o in self.options):
            raise ValueError(f"options of column {self.key!r} must be unique non-empty texts")
        if self.width is not None and not 0 < self.width <= MAX_WIDTH:
            raise ValueError(f"width of column {self.key!r} outside 1..{MAX_WIDTH}")
        if self.format not in (None, "money") or (self.format and self.type != "number"):
            raise ValueError(f"column {self.key!r}: format is `money`, for number columns")
        if self.align not in (None, "left", "center", "right"):
            raise ValueError(f"column {self.key!r}: align is left, center or right")

    def to_json(self) -> dict[str, Any]:
        out: dict[str, Any] = {"key": self.key, "title": self.title, "type": self.type, "editable": self.editable}
        if self.options:
            out["options"] = list(self.options)
        if self.width is not None:
            out["width"] = self.width
        if self.required:
            out["required"] = True
        if self.format:
            out["format"] = self.format
        if self.align:
            out["align"] = self.align
        return out

    def wire(self, value: Any) -> Any:
        """The initial value as it goes to the JS (dates in ISO, several as a list); `ValueError` if it does not fit
        the type."""
        if value is None:
            return None
        if self.type == "multi":
            if not isinstance(value, (list, tuple)) or not all(isinstance(o, str) for o in value):
                raise ValueError(f"column {self.key!r} (multi) wants a list or tuple of texts")
            return list(value)
        if self.type == "date":
            day = value.date() if isinstance(value, datetime) else value
            if not isinstance(day, date):
                raise ValueError(f"column {self.key!r} (date) wants `datetime.date`")
            return day.isoformat()
        if self.type == "checkbox" and not isinstance(value, bool):
            raise ValueError(f"column {self.key!r} (checkbox) wants bool")
        if self.type == "number":
            return self._clean_number(value)
        return value

    def clean(self, raw: Any) -> Any:
        """Validate and convert what the page sent to the column type; `ValueError` if it does not fit."""
        value = getattr(self, f"_clean_{self.type}")(raw)
        if self.required and value in (None, "", ()):
            raise ValueError(f"column {self.key!r} is required")
        return value

    def _clean_text(self, raw: Any) -> str:
        if raw is None:
            return ""
        if not isinstance(raw, str) or len(raw) > MAX_TEXT:
            raise ValueError("invalid text")
        return raw

    def _clean_number(self, raw: Any) -> int | float | None:
        if raw is None or raw == "":
            return None
        try:
            finite = isinstance(raw, (int, float)) and not isinstance(raw, bool) and math.isfinite(raw)
        except OverflowError:  # int too large for float
            finite = False
        if not finite:
            raise ValueError("invalid number")
        return int(raw) if isinstance(raw, float) and raw.is_integer() else raw

    def _clean_checkbox(self, raw: Any) -> bool:
        if not isinstance(raw, bool):
            raise ValueError("invalid checkbox value")
        return raw

    def _clean_select(self, raw: Any) -> str | None:
        if raw is None or raw == "":
            return None
        if raw not in self.options:
            raise ValueError(f"{raw!r} is not an option of column {self.key!r}")
        return raw

    def _clean_multi(self, raw: Any) -> tuple[str, ...]:
        if raw is None:
            return ()
        if not isinstance(raw, (list, tuple)) or not all(isinstance(o, str) and o in self.options for o in raw):
            raise ValueError(f"invalid options in column {self.key!r}")
        if len(set(raw)) != len(raw):
            raise ValueError(f"duplicate options in column {self.key!r}")
        return tuple(raw)

    def _clean_date(self, raw: Any) -> date | None:
        if raw is None or raw == "":
            return None
        if not isinstance(raw, str):
            raise ValueError("invalid date")
        return date.fromisoformat(raw)

    def _clean_url(self, raw: Any) -> str:
        text = self._clean_text(raw)
        if not text:
            return ""
        parts = urlsplit(text)
        if parts.scheme not in URL_SCHEMES or (parts.scheme != "mailto" and not parts.netloc):
            raise ValueError("invalid link: use http, https or mailto")
        return text


def _row_id(row: Any) -> str | int:
    value = row.get("id") if isinstance(row, dict) else getattr(row, "id", None)
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise ValueError("every DataGrid row needs an `id` (text or integer)")
    return value


def _field(row: Any, key: str) -> Any:
    return row.get(key) if isinstance(row, dict) else getattr(row, key, None)


def _with(row: Any, key: str, value: Any) -> Any:
    """The row with one field replaced, without touching the original (dict, dataclass or any object)."""
    if isinstance(row, dict):
        return {**row, key: value}
    if dataclasses.is_dataclass(row) and not isinstance(row, type):
        return dataclasses.replace(row, **{key: value})
    clone = copy.copy(row)
    setattr(clone, key, value)
    return clone


@dataclass(frozen=True, slots=True)
class GridEdit:
    """One edit: the cell (`row` = row id, `key` = column) and the `value` already converted by the column type.

    A paste arrives in a single event: the first cell stays here and the rest in `more`. `cells` lists all.
    """

    row: str | int
    key: str
    value: Any
    more: tuple[GridEdit, ...] = ()

    @property
    def cells(self) -> tuple[GridEdit, ...]:
        return (dataclasses.replace(self, more=()), *self.more)

    def apply(self, rows: Iterable[Any]) -> tuple[Any, ...]:
        """The rows with the edit(s) applied; the originals do not change."""
        wanted: dict[str | int, dict[str, Any]] = {}
        for cell in self.cells:
            wanted.setdefault(cell.row, {})[cell.key] = cell.value
        out = []
        for row in rows:
            for key, value in wanted.get(_row_id(row), {}).items():
                row = _with(row, key, value)
            out.append(row)
        return tuple(out)


def _clean_edit(data: Any, rows: dict[str | int, Any], cols: dict[str, GridColumn], limit: int = MAX_EDITS) -> GridEdit:
    if not isinstance(data, (list, tuple)) or not 0 < len(data) <= limit:
        raise ValueError("invalid edit")
    cells: list[GridEdit] = []
    for item in data:
        if not isinstance(item, (list, tuple)) or len(item) != 3:
            raise ValueError("invalid edit")
        row_id, key, raw = item
        col = cols.get(key) if isinstance(key, str) else None
        if col is None or isinstance(row_id, bool) or not isinstance(row_id, (str, int)) or row_id not in rows:
            raise ValueError("unknown row or column")
        if not col.editable:
            raise ValueError(f"column {key!r} is read-only")
        cells.append(GridEdit(row_id, key, col.clean(raw)))
    return dataclasses.replace(cells[0], more=tuple(cells[1:]))


def _clip_text(col: GridColumn, value: Any) -> str:
    """A cell as the clipboard holds it, as the page writes it: the locale's decimal and date order."""
    value = col.wire(value)
    match col.type:
        case _ if value is None:
            text = ""
        case "number":
            text = str(value).replace(".", current().locale.decimal)
        case "checkbox":
            text = "true" if value else "false"
        case "multi":
            text = ", ".join(value)
        case "date":
            text = format_date(date.fromisoformat(value))
        case _:
            text = str(value)
    return " ".join(text.replace("\t", " ").replace("\r", " ").split("\n"))


def _row_span(data: Any, count: int) -> range:
    ok = isinstance(data, (list, tuple)) and len(data) == 2 and all(type(n) is int for n in data)
    if not ok or not 0 <= data[0] <= data[1] < count:
        raise ValueError("invalid row range")
    return range(data[0], data[1] + 1)


def _window_range(
    node: Node, items: tuple[Any, ...], ids: list[str | int], cols: dict[str, GridColumn]
) -> Callable[[Any], tuple[str, Any] | None]:
    """The check of the `range` event of a windowed grid, which reads and writes the real rows by place:
    `{op: "copy" | "clear" | "toggle", rows: [first, last], cols: [keys]}` (`toggle` adds `value`, a bool)
    or `{op: "paste", cells: [[row, key, value], ...]}`.
    It gives `("copy", text)`, `("edit", (handler, value))`, `("limit", cells)` above `MAX_RANGE`, or `None` for nothing
    to do. An edit is checked, and converted, by whatever the grid's own `edit` event does with the page's data."""

    def edit(picks: list[list[Any]]) -> tuple[str, Any] | None:
        callback = node.events.get("edit")
        if callback is None:
            raise ValueError("the grid is read-only")
        return ("edit", (callback.fn, callback.clean(picks) if callback.clean else picks)) if picks else None

    def clean(data: Any) -> tuple[str, Any] | None:
        op = data.get("op") if isinstance(data, dict) else None
        if op == "paste":
            cells = data.get("cells")
            if not isinstance(cells, (list, tuple)) or not all(
                isinstance(c, (list, tuple)) and len(c) == 3 for c in cells
            ):
                raise ValueError("invalid paste")
            if len(cells) > MAX_RANGE:
                return "limit", len(cells)
            if not all(type(r) is int and 0 <= r < len(ids) for r, _, _ in cells):
                raise ValueError("unknown row")
            return edit([[ids[r], key, value] for r, key, value in cells])
        if op not in ("copy", "clear", "toggle"):
            raise ValueError("unknown range operation")
        rows, keys = _row_span(data.get("rows"), len(ids)), data.get("cols")
        if not isinstance(keys, (list, tuple)) or not keys or not all(k in cols for k in keys):
            raise ValueError("unknown column")
        if len(rows) * len(keys) > MAX_RANGE:
            return "limit", len(rows) * len(keys)
        if op == "copy":
            return "copy", "\n".join("\t".join(_clip_text(cols[k], _field(items[r], k)) for k in keys) for r in rows)
        if op == "toggle":
            value = data.get("value")
            if type(value) is not bool:
                raise ValueError("invalid toggle")
            ticks = [k for k in keys if cols[k].editable and cols[k].type == "checkbox"]
            return edit([[ids[r], k, value] for r in rows for k in ticks])
        open_ = [k for k in keys if cols[k].editable and not cols[k].required]
        return edit([[ids[r], k, EMPTY.get(cols[k].type)] for r in rows for k in open_])

    return clean


def _range_done(state: Any, result: tuple[str, Any] | None) -> None:
    """The handler of a checked `range`: text to the clipboard, the edit to the grid's own handler, too many cells
    to a toast."""
    match result:
        case ("copy", text):
            to_clipboard(text)
        case ("edit", (handler, value)):
            deliver(handler, value)
        case ("limit", size):
            toast(t("grid.range_limit", total=size, max=MAX_RANGE), tone="destructive")


def _clean_ids(data: Any, rows: dict[str | int, Any]) -> tuple[str | int, ...]:
    if not isinstance(data, (list, tuple)) or not 0 < len(data) <= len(rows):
        raise ValueError("invalid row list")
    known = all(not isinstance(i, bool) and isinstance(i, (str, int)) and i in rows for i in data)
    if not known or len(set(data)) != len(data):
        raise ValueError("unknown row")
    return tuple(data)


def _clean_window_ids(data: Any, known: dict[str | int, Any]) -> tuple[str | int, ...]:
    """The rows to delete from a windowed grid: a list of ids, or `{"all": [ids left out]}` after "select all" (the
    page does not hold the rows). Ids that are not rows any more (a filter dropped them) are left out."""
    left = None
    if isinstance(data, dict) and set(data) == {"all"} and isinstance(data["all"], (list, tuple)):
        left, data = data["all"], list(known)
    if not isinstance(data, (list, tuple)) or not all(
        not isinstance(i, bool) and isinstance(i, (str, int)) for i in (*data, *(left or ()))
    ):
        raise ValueError("invalid row list")
    skip = set(left or ())
    ids = tuple(i for i in dict.fromkeys(data) if i in known and i not in skip)
    if not ids:
        raise ValueError("unknown row")
    return ids


def _clean_layout(data: Any, cols: dict[str, GridColumn]) -> tuple[tuple[str, int | None], ...]:
    if not isinstance(data, (list, tuple)) or not all(isinstance(i, (list, tuple)) and len(i) == 2 for i in data):
        raise ValueError("invalid column order")
    out = []
    for key, width in data:
        valid = width is None or (
            not isinstance(width, bool) and isinstance(width, (int, float)) and 0 < width <= MAX_WIDTH
        )
        if not isinstance(key, str) or key not in cols or not valid:
            raise ValueError("invalid column or width")
        out.append((key, None if width is None else round(width)))
    if sorted(k for k, _ in out) != sorted(cols):
        raise ValueError("the order must list each column once")
    return tuple(out)


def _wire_rows(
    items: tuple[Any, ...], ids: list[str | int], cols: dict[str, GridColumn], windowed: bool
) -> dict[str, Any]:
    """The rows as props: every cell, or only the count when windowed."""
    if windowed:
        return {"windowed": True, "count": len(items), "version": current_builder().table_version(items)}
    rows = [{"id": i, "v": {k: c.wire(_field(r, k)) for k, c in cols.items()}} for i, r in zip(ids, items, strict=True)]
    return {"rows": rows}


class DataGrid(Node):
    """Editable grid in the style of a notes app database table: each column has a type and the
    cells are edited in place.

    `DataGrid(Tasks.rows, [GridColumn("title", "Title"), GridColumn("done", "Done", "checkbox")], on_edit=Tasks.edit)`

    Components after `columns` (or inside `with DataGrid(...):`) fill a footer pinned under the rows, outside the
    scroll and across the full width: totals or a status line. `DataGrid(rows, cols, Text(f"{n} rows"))`.

    `rows` is a tuple of dicts or objects with `id` (text or integer, unique). `on_edit(state, edit)` receives a
    `GridEdit` already validated and converted by the type; the handler writes `edit.apply(rows)`. If the handler
    does not write (or the page sent an invalid value, which raises `ValueError`), the cell goes back to the previous
    value.
    `on_add(state)` binds the "+ New" row; `on_delete(state, ids)` receives the ids of the ticked rows (Delete, or the
    row menu); `on_columns(state, order)` receives `((key, width), ...)` after dragging or resizing a column;
    `on_open(state, id)` receives the id of a row opened from the row menu (right click) or with Alt+Enter.
    Spreadsheet keyboard: arrows, Tab, Enter, F2, Esc, Delete, Space (checkbox), Shift+arrows (range), Ctrl+C and
    Ctrl+V (TSV, pasted as a single `GridEdit`). On the header (up arrow): Alt+←/→ moves the column and
    Alt+Shift+←/→ changes the width. `url` column: Ctrl+click (or Enter, if not editable) opens the link. An initial
    value that does not fit the column type raises `ValueError`. Without `on_edit` the grid is read-only.

    Above `WINDOW_ROWS` rows (or with `window=True`; `window=False` never) the grid is windowed: it keeps a fixed
    row height, sends the page only the row count and draws just the rows in view, which the page asks Python for
    while it scrolls (the same call as the virtual `Table`). Editing, keyboard, ticking, column changes and
    the row menu work as before; "select all" ticks every row, including those not drawn, and `on_delete` gets all
    their ids. Copy, paste, Backspace and Space over a range read and write the real rows in Python, whether the page
    holds them or not: up to `MAX_RANGE` cells at a time (above it a toast says so), the edits reaching `on_edit` as one
    `GridEdit`. `reset=` (any value) sends a windowed grid back to the top when it changes: `DataView` passes its
    query, so a filter starts at the first row.
    """

    kind = "datagrid"

    def __init__(
        self,
        rows: Iterable[Any],
        columns: Sequence[GridColumn],
        *footer: Any,
        on_edit: Handler | None = None,
        on_add: Handler | None = None,
        on_delete: Handler | None = None,
        on_columns: Handler | None = None,
        on_open: Handler | None = None,
        label: str | None = None,
        window: bool | None = None,
        **props: Any,
    ) -> None:
        cols = {c.key: c for c in columns}
        if not cols or len(cols) != len(columns):
            raise ValueError("DataGrid needs columns with unique `key`s")
        items = tuple(rows)
        ids = [_row_id(row) for row in items]
        by_id = dict(zip(ids, items, strict=True))
        if len(by_id) != len(items):
            raise ValueError("DataGrid row `id`s must be unique")
        windowed = len(items) > WINDOW_ROWS if window is None else window
        wire = _wire_rows(items, ids, cols, windowed)
        super().__init__(
            *footer,
            columns=[c.to_json() for c in columns],
            **wire,
            editable=True if on_edit else None,
            addable=True if on_add else None,
            deletable=True if on_delete else None,
            openable=True if on_open else None,
            add_icon=icon_svg("plus") if on_add else None,
            calendar_icon=icon_svg("calendar") if any(c.type == "date" for c in cols.values()) else None,
            label=label,
            **props,
        )
        self.data = items if windowed else None  # what stays in Python for `slice_rows`
        self.ids = ids
        self.cols = cols
        self._bind_events(items, by_id, windowed, on_edit, on_add, on_delete, on_columns, on_open)

    def _bind_events(
        self,
        items: tuple[Any, ...],
        by_id: dict[str | int, Any],
        windowed: bool,
        on_edit: Handler | None,
        on_add: Handler | None,
        on_delete: Handler | None,
        on_columns: Handler | None,
        on_open: Handler | None,
    ) -> None:
        ids, cols = self.ids, self.cols
        self.on("edit", on_edit, clean=lambda d: _clean_edit(d, by_id, cols, MAX_RANGE if windowed else MAX_EDITS))
        self.on("add", on_add, clean=lambda d: None)
        if windowed:
            self.on("range", _range_done, clean=_window_range(self, items, ids, cols))
        self.on("delete", on_delete, clean=lambda d: (_clean_window_ids if windowed else _clean_ids)(d, by_id))
        self.on("columns", on_columns, clean=lambda d: _clean_layout(d, cols))
        self.on("open", on_open, clean=lambda d: _clean_ids([d], by_id)[0])

    def slice_rows(self, start: Any, end: Any) -> dict[str, Any]:
        """Rows `[start, end)` of a windowed grid as `{"id", "v"}`, at most `MAX_SLICE`; the page asks as it scrolls."""
        count = len(self.ids)
        if not all(type(n) is int for n in (start, end)):
            return {"rows": [], "count": count}
        first = max(0, min(start, count))
        last = min(count, max(first, end), first + MAX_SLICE)
        rows = [
            {"id": self.ids[i], "v": {k: c.wire(_field(self.data[i], k)) for k, c in self.cols.items()}}
            for i in range(first, last)
        ]
        return {"rows": rows, "count": count}
