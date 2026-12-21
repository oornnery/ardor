"""The DataGrid page."""

from __future__ import annotations

from ardor import DataGrid, GridColumn, Text

from ...components import demo, page
from ...registry import docs
from .state import GridState

STATUS = ("To do", "In progress", "Review", "Done")
TAGS = ("Design", "Backend", "Bug", "Docs", "Urgent")
OWNERS = ("Ann", "Ben", "Cara", "Dan")


COLUMNS = (
    GridColumn("title", "Title", width=240, required=True),
    GridColumn("status", "Status", "select", STATUS, width=140),
    GridColumn("tags", "Tags", "multi", TAGS, width=200),
    GridColumn("owner", "Owner", "select", OWNERS, width=130),
    GridColumn("due", "Due", "date", width=120),
    GridColumn("estimate", "Estimate (h)", "number", width=130),
    GridColumn("done", "Done", "checkbox", width=80),
    GridColumn("link", "Link", "url", width=200),
)


def grid_basic(s):
    yield DataGrid(
        s.grid.rows,
        COLUMNS,
        on_edit=GridState.edit,
        on_add=GridState.add,
        on_delete=GridState.delete,
        on_columns=GridState.columns,
        label="Tasks",
        key="tasks-grid",
    )
    yield Text(s.grid.last, muted=True, size="sm")
    yield Text(f"{len(s.grid.rows)} task(s) · columns: {s.grid.order or 'original order'}", muted=True, size="sm")


def grid_readonly(s):
    cols = (
        GridColumn("title", "Title"),
        GridColumn("status", "Status", "select", STATUS),
        GridColumn("done", "Done", "checkbox"),
    )
    yield DataGrid(s.grid.rows, cols, label="Tasks, read-only")


@docs("data", "DataGrid")
def data_grid(s):
    yield page(
        "DataGrid",
        "An editable grid in the style of a notes app database table: each column has a type and the "
        "cell is edited in place. Spreadsheet keyboard, ranges, TSV copy and paste, and draggable column "
        "width and order.",
        demo(
            grid_basic,
            "Tasks",
            "Click a cell; arrows, Tab and Enter move; typing edits; Esc cancels; Delete clears; Shift+arrows or "
            "dragging select a range; Ctrl+C and Ctrl+V copy and paste TSV. Check rows and use Delete (or right "
            "click) to remove them. On a date, the button opens the calendar; on a link, Ctrl+click opens the page. "
            "Up arrow on the first item goes to the header: Alt+←/→ moves the column and Alt+Shift+←/→ changes the "
            "width; left arrow goes to the checkbox and Space checks. A value Python rejects "
            "reverts to the previous one.",
        ),
        demo(grid_readonly, "Read-only", "Without `on_edit` nothing is edited; navigation and copy still work."),
        props={
            "rows": "Tuple of dicts or objects with an `id` (text or integer, unique).",
            "columns": "List of `GridColumn(key, title, type, options, width, editable, required, format, align)`.",
            "on_edit": "Handler `(state, edit)`: a validated and converted `GridEdit`; `edit.apply(rows)` writes it.",
            "on_add": 'Handler `(state)` for the "+ New" row.',
            "on_delete": "Handler `(state, ids)` for the checked rows (Delete or the row menu).",
            "on_open": "Handler `(state, id)` for a row opened from the row menu or with Alt+Enter.",
            "on_columns": "Handler `(state, ((key, width), ...))` after dragging or resizing a column.",
            "label": "Grid name for screen readers.",
            "window": "`None` (default): past `WINDOW_ROWS` rows the grid draws only the rows in view, at a fixed "
            "row height, and the page asks Python for the rest as it scrolls. `True` or `False` forces it. "
            "See the DataView page for twenty thousand rows.",
        },
        also=("GridColumn", "GridEdit"),
    )
