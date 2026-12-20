"""Data: DataTable, Table, List, Pagination, Log and Tree."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from ardor import (
    Avatar,
    Badge,
    Button,
    Column,
    DataTable,
    List,
    Log,
    MenuItem,
    Pagination,
    Row,
    State,
    Table,
    TableColumn,
    TableState,
    Text,
    Tree,
    TreeItem,
    toast,
)

from ..kit import Dice, demo, page
from ..registry import docs

CUSTOMERS = (
    "Ann Smith",
    "Ben Lee",
    "Cara Dunn",
    "Dan Reed",
    "Ella Price",
    "Finn Nolan",
    "Gia Hale",
    "Hugo Moss",
)
STATUS = ("Paid", "Pending", "Cancelled", "Refunded")


@dataclass(frozen=True, slots=True)
class Order:
    number: int
    customer: str
    status: str
    total: float
    day: date


def make_orders(count: int = 40) -> tuple[Order, ...]:
    rng = Dice(7)
    start = date(2026, 1, 1)
    return tuple(
        Order(
            1000 + n,
            rng.choice(CUSTOMERS),
            rng.choice(STATUS),
            round(rng.uniform(40, 2800), 2),
            start + timedelta(days=rng.randrange(300)),
        )
        for n in range(count)
    )


PROJECT = (
    TreeItem(
        "src",
        "src",
        [
            TreeItem("app", "app", [TreeItem("main", "main.py"), TreeItem("views", "views.py")]),
            TreeItem("models", "models.py"),
        ],
    ),
    TreeItem("tests", "tests", [TreeItem("t1", "test_views.py"), TreeItem("t2", "test_models.py")]),
    TreeItem("readme", "README.md"),
)
BOOT_LOG = (
    "10:02:11 INFO  server started on port 8000",
    "10:02:11 INFO  connected to database ardor_dev",
    "10:02:14 WARN  cache empty, warming up",
    "10:02:15 INFO  GET /orders 200 12ms",
    "10:02:19 ERROR POST /payments 502 card declined",
)


class DataState(State):
    orders: tuple[Order, ...] = make_orders()
    table: TableState = TableState()
    table_plain: TableState = TableState()
    table_virtual: TableState = TableState()
    sort: tuple[str, bool] | None = ("number", False)
    picked: int | None = None
    checked: tuple[int, ...] = (2,)
    list_sel: int | None = 1
    list_names: tuple[str, ...] = ()
    page: int = 3
    page_small: int = 1
    log: tuple[str, ...] = BOOT_LOG
    expanded: tuple[str, ...] = ("src", "app")
    tree_sel: str | None = "views"

    def pick(self, row: Order) -> None:
        self.picked = row.number

    def copy_number(self, row: Order) -> None:
        toast(f"Order {row.number} copied")

    def cancel(self, row: Order) -> None:
        toast(f"Order {row.number} cancelled", tone="destructive")

    def check(self, row_id: int, on: bool) -> None:
        self.checked = tuple(sorted({*self.checked, row_id} if on else set(self.checked) - {row_id}))

    def check_all(self, on: bool) -> None:
        self.checked = tuple(range(8)) if on else ()

    def pick_fruit(self, name: str) -> None:
        self.list_names = (*self.list_names, name)[-3:]

    def pick_row(self, index: int) -> None:
        self.list_sel = index

    def add_log(self) -> None:
        n = len(self.log)
        self.log = (*self.log, f"10:03:{n:02d} INFO  GET /customers/{n} 200 {8 + n}ms")

    def clear_log(self) -> None:
        self.log = ()

    def pick_node(self, node: str) -> None:
        self.tree_sel = node


# ---------------------------------------------------------------- DataTable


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


# ---------------------------------------------------------------- Table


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


# ---------------------------------------------------------------- List

FRUITS = ("Apple", "Banana", "Orange", "Mango", "Grape")


def list_basic(s):
    yield List(FRUITS, on_pick=DataState.pick_fruit, selected=None, width="100%")
    yield Text(f"Picked: {', '.join(s.data.list_names) or 'none'}", muted=True, size="sm")


def list_render(s):
    people = ("Ann Smith", "Ben Lee", "Cara Dunn")
    yield List(
        range(len(people)),
        lambda i: Row(Avatar(name=people[i]), Text(people[i]), Badge("active", tone="success", dot=True), gap=3),
        on_pick=DataState.pick_row,
        selected=s.data.list_sel,
        width="100%",
    )


def list_disabled(s):
    yield List(FRUITS, disabled=lambda fruit: fruit in ("Orange", "Grape"), on_pick=DataState.pick_fruit, width="100%")
    yield Text(
        "Arrows and PageUp/PageDown skip the disabled ones; type a letter to jump to an item.", muted=True, size="sm"
    )


def list_empty():
    yield List([], empty="No tasks here", width="100%")


@docs("data", "List")
def list_doc(s):
    yield page(
        "List",
        "A simple list with choice by click, Enter and arrows. For huge lists, use `Table`.",
        demo(list_basic, "Default", "The item becomes text; `on_pick` receives the item itself.", width=20),
        demo(list_render, "Rich items", "`render(item)` returns any component; `selected` marks one.", width=30),
        demo(list_disabled, "Disabled and type-ahead", "`disabled(item)` blocks the item.", width=30),
        demo(list_empty, "Empty", width=20),
        props={
            "items": "The items, of any type.",
            "render": "Function item -> component or text.",
            "on_pick": "Handler called with the clicked item.",
            "selected": "Index of the marked item.",
            "disabled": "Function item -> bool; items that return True cannot be chosen.",
            "empty": "Text when there are no items.",
        },
    )


# ---------------------------------------------------------------- Pagination


def pagination_basic(s):
    first = (s.data.page - 1) * 5
    with Column(gap=1):
        for n in range(first, first + 5):
            yield Text(f"Order #{1000 + n}", size="sm", key=f"p{n}")
    yield Pagination(DataState.page, pages=12)


def pagination_few(s):
    yield Pagination(DataState.page_small, pages=4)


def pagination_handler(s):
    yield Pagination(1, pages=6, on_change=DataState.pick_row)
    yield Text(f"Last index received: {s.data.list_sel}", muted=True, size="sm")


@docs("data", "Pagination")
def pagination_page(s):
    yield page(
        "Pagination",
        "Numbered pages with previous and next, and an ellipsis when there are many.",
        demo(pagination_basic, "Default", "`Pagination(State.field, pages=12)` reads and writes the page by itself."),
        demo(pagination_few, "Few pages"),
        demo(
            pagination_handler,
            "With a handler",
            "`on_change` receives the chosen number, replacing the automatic write.",
        ),
        props={
            "target": "The `int` field with the current page (starts at 1).",
            "pages": "How many pages there are.",
            "on_change": "Handler that receives the page.",
        },
    )


# ---------------------------------------------------------------- Log


def log_basic(s):
    with Row(gap=2):
        yield Button("New request", size="sm", variant="outline", icon="plus", on_click=DataState.add_log)
        yield Button("Clear", size="sm", variant="ghost", on_click=DataState.clear_log)
    yield Log(s.data.log, follow=True, height=36, width="100%")


def log_text():
    yield Log("Compiling...\nLinking...\nDone in 1.2s", height=24, width="100%")


@docs("data", "Log")
def log_page(s):
    yield page(
        "Log",
        "Lines in a monospaced font, auto-scrolling to the end when new lines arrive.",
        demo(log_basic, "Default", "With `follow=True` (the default) the area follows what arrives.", width=44),
        demo(log_text, "From a text", "A `str` with line breaks works too.", width=30),
        props={
            "lines": "A list of lines or a `str` with line breaks.",
            "follow": "Scrolls to the end by itself when new lines arrive.",
            "on_scroll": "Same as `Scroll`: `on_scroll(state, event)` with a `ScrollEvent`.",
            "height": "Height of the area: a scale number or CSS.",
        },
    )


# ---------------------------------------------------------------- Tree


def tree_basic(s):
    yield Tree(PROJECT, expanded=DataState.expanded, selected=DataState.tree_sel, label="Project", width="100%")
    yield Text(f"Selected: {s.data.tree_sel or 'nothing'}", muted=True, size="sm")


def tree_handler(s):
    yield Tree(PROJECT, on_pick=DataState.pick_node, label="Files", width="100%")
    yield Text(f"Clicked: {s.data.tree_sel}", muted=True, size="sm")


def tree_closed():
    yield Tree(PROJECT[:2], label="Folders", width="100%")


@docs("data", "Tree")
def tree_page(s):
    yield page(
        "Tree",
        "An accessible tree: arrows navigate, Enter picks, right and left open and close.",
        demo(
            tree_basic,
            "With state",
            "`expanded` and `selected` bind to fields; the state knows what is open.",
            width=22,
        ),
        demo(tree_handler, "With a handler", "`on_pick` receives the node id.", width=22),
        demo(tree_closed, "Unbound", "Without state, the tree still opens, closes and selects locally.", width=22),
        props={
            "nodes": "List of `TreeItem(id, label, children)`.",
            "expanded": "A field with the tuple of open ids.",
            "selected": "A field with the selected id.",
            "on_pick": "Handler that receives the id of the chosen node.",
            "on_toggle": "Handler that receives `(id, open)`.",
        },
        also=("TreeItem",),
    )
