"""The DataTable page."""

from __future__ import annotations

from ardor import DataTable, MenuItem, TableColumn, Text

from ...components import demo, page
from ...registry import docs
from .state import DataState


def datatable_basic(s):
    columns = [
        TableColumn("number", "Order", width="6rem", sortable=True),
        TableColumn("customer", "Customer", sortable=True, searchable=True),
        TableColumn("status", "Status", width="9rem", sortable=True, badge={"Paid": "success", "Pending": "warning"}),
        TableColumn("total", "Total", width="8rem", sortable=True, format="money"),
    ]
    yield DataTable(s.data.orders, columns, state=DataState.table, page_size=6, key="orders")
    marked = [s.data.orders[i] for i in s.data.table.selected]
    total = sum(o.total for o in marked)
    yield Text(f"Sum of the selected: ${total:,.2f}", muted=True, size="sm")


def datatable_actions(s):
    columns = [
        TableColumn("number", "Order", width="6rem"),
        TableColumn("customer", "Customer"),
        TableColumn("day", "Date", width="8rem", format="date"),
    ]
    yield DataTable(
        s.data.orders[:12],
        columns,
        state=DataState.table_plain,
        page_size=5,
        select=False,
        actions=[MenuItem("Copy number", DataState.copy_number), MenuItem("Cancel", DataState.cancel)],
        placeholder="Search customer...",
        key="orders-actions",
    )


def datatable_virtual(s):
    columns = [TableColumn("number", "Order", width="6rem", sortable=True), TableColumn("customer", "Customer")]
    yield DataTable(
        s.data.orders, columns, state=DataState.table_virtual, select=False, on_pick=DataState.pick, key="v"
    )


@docs("data", "DataTable")
def data_table_page(s):
    yield page(
        "DataTable",
        "The shadcn data table, ready made: filter, visible columns, sorting, selection, footer and pagination.",
        demo(
            datatable_basic,
            "Complete",
            "Click a header to sort or search only that column; hold and drag to move the column. "
            "The `TableState` keeps it all.",
            width=44,
        ),
        demo(
            datatable_actions,
            "With a menu per row",
            "`actions` puts a ⋯ menu on each row; without `select` the checkbox column goes away.",
            width=40,
        ),
        demo(
            datatable_virtual,
            "Without pagination",
            "Without `page_size` the table scrolls. `on_pick` receives the clicked row.",
            width=34,
        ),
        props={
            "rows": "The rows: dataclasses, dicts or tuples.",
            "columns": "List of `TableColumn`.",
            "state": "A `TableState` field of the state: filter, row order, columns (visible, position, filter) "
            "and page.",
            "page_size": "Rows per page; with no value the table scrolls.",
            "select": "Shows the selection checkboxes.",
            "actions": "Items of the ⋯ menu of each row; the handler receives the row.",
            "on_pick": "Handler called with the clicked row.",
            "placeholder": "Text of the filter field.",
        },
        also=("TableState",),
    )
