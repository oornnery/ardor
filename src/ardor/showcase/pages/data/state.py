"""The data group state: what its demos change."""

from __future__ import annotations

from datetime import date

from ardor import (
    CalendarEvent,
    DataQuery,
    EventMove,
    Field,
    GridEdit,
    RowChange,
    State,
    TableState,
    toast,
)

from .database_samples import EVENTS, FORMULA, PROJECTS, WORK
from .database_samples import TASKS as DB_TASKS
from .samples import BOOT_LOG, TASKS, Order, Task, make_orders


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


class GridState(State):
    rows: tuple[Task, ...] = TASKS
    next_id: int = 5
    last: str = "Click a cell and type, or use the arrows and Enter."
    order: str = ""

    def edit(self, edit: GridEdit) -> None:
        self.rows = edit.apply(self.rows)
        cells = edit.cells
        self.last = f"{len(cells)} cell(s): {edit.key} = {edit.value!r}"

    def add(self) -> None:
        self.rows = (*self.rows, Task(self.next_id, ""))
        self.next_id += 1

    def delete(self, ids: tuple[int, ...]) -> None:
        self.rows = tuple(r for r in self.rows if r.id not in ids)
        self.last = f"{len(ids)} row(s) deleted"

    def columns(self, layout: tuple[tuple[str, int | None], ...]) -> None:
        self.order = ", ".join(f"{k}:{w or 'auto'}" for k, w in layout)


class TreeTableState(State):
    open: tuple[str, ...] = ("src",)
    picked: str | None = "main.py"
    open_all: tuple[str, ...] = ("src", "ardor", "docs")


class DatabaseState(State):
    """The DataView and EventCalendar demos: the rows, the view and query, what is open."""

    tasks: tuple[dict, ...] = DB_TASKS
    view: str = "table"
    query: DataQuery = DataQuery()
    opened: int | None = None
    showing: bool = False
    projects: tuple[dict, ...] = PROJECTS
    work: tuple[dict, ...] = WORK
    formula: Field = Field(FORMULA)
    events: tuple[CalendarEvent, ...] = EVENTS
    week: tuple[CalendarEvent, ...] = EVENTS
    last: str = "Drag an event to another day, or click one."
    next_event: int = 100

    def change(self, change: RowChange) -> None:
        self.tasks = change.apply(self.tasks)

    def change_work(self, change: RowChange) -> None:
        self.work = change.apply(self.work)

    def change_projects(self, change: RowChange) -> None:
        self.projects = change.apply(self.projects)

    def open(self, key: int) -> None:
        self.opened = key
        self.showing = True

    def move(self, move: EventMove) -> None:
        self.events = move.apply(self.events)
        self.last = f"{move.event.title} moved to {move.start:%a %d %b}"

    def move_week(self, move: EventMove) -> None:
        self.week = move.apply(self.week)

    def show(self, event: CalendarEvent) -> None:
        self.last = f"Opened {event.title} ({event.start:%a %d %b})"

    def create(self, day: date) -> None:
        event = CalendarEvent(f"e{self.next_event}", "New event", day, color="success")
        self.next_event += 1
        self.events = (*self.events, event)
        self.last = f"Added an event on {day:%a %d %b}"

    def create_task(self, day: date) -> None:
        row = {**DB_TASKS[0], "id": max(r["id"] for r in self.tasks) + 1, "title": "New task", "due": day}
        self.tasks = (*self.tasks, {**row, "status": "To do", "done": False})
