"""The Table page."""

from __future__ import annotations

from ardor import Table, TableColumn, Text

from ...components import demo, page
from ...registry import docs
from .state import DataState


def table_sort(s):
    column, desc = s.data.sort or ("number", False)
    rows = sorted(s.data.orders[:8], key=lambda o: getattr(o, column), reverse=desc)
    columns = [
        TableColumn("number", "Order", width="6rem", sortable=True),
        TableColumn("customer", "Customer", sortable=True),
        TableColumn("total", "Total", width="8rem", sortable=True, format="money"),
    ]
    yield Table(rows, columns, sort=DataState.sort, on_pick=DataState.pick, fit=True)
    yield Text(f"Picked order: {s.data.picked or 'none'}", muted=True, size="sm")


def table_format(s):
    columns = [
        TableColumn("customer", "Customer"),
        TableColumn(
            "status",
            "Status",
            width="9rem",
            badge={"Paid": "success", "Pending": "warning", "Cancelled": "destructive"},
        ),
        TableColumn("total", "Total", width="8rem", format="money"),
        TableColumn("day", "Date", width="8rem", format="date"),
    ]
    yield Table(s.data.orders[:6], columns, fit=True)


def table_check(s):
    rows = s.data.orders[:8]
    columns = [TableColumn("number", "Order", width="6rem"), TableColumn("customer", "Customer")]
    yield Table(
        rows, columns, checked=s.data.checked, on_check=DataState.check, on_check_all=DataState.check_all, fit=True,
    )  # fmt: skip
    yield Text(f"{len(s.data.checked)} of {len(rows)} selected", muted=True, size="sm")


def table_empty():
    yield Table([], [TableColumn("name", "Name")], empty="No customers registered", fit=True)


@docs("data", "Table")
def table_page(s):
    yield page(
        "Table",
        "A virtual table: 50 thousand rows without putting any in the tree. It is the base of `DataTable`.",
        demo(table_sort, "Sortable", "The header emits `sort`; your state sorts the rows.", width=36),
        demo(
            table_format, "Formats and badges", "`format` and `badge` format the column with no extra code.", width=40
        ),
        demo(table_check, "With selection", "`checked`, `on_check` and `on_check_all` wire the checkboxes.", width=30),
        demo(table_empty, "Empty", "`empty` is the text when there are no rows.", width=26),
        props={
            "rows": "Dataclasses, dicts or tuples.",
            "columns": "List of `TableColumn`.",
            "sort": "A `(column, descending)` field of the state.",
            "on_pick": "Handler called with the clicked row.",
            "checked": "Ids of the checked rows; wires the checkbox column.",
            "actions": "Items of the ⋯ menu per row.",
            "fit": "Removes the height cap (short or paginated tables).",
            "empty": "Text when there are no rows.",
        },
        also=("TableColumn",),
    )
