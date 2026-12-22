"""The data group state: what its demos change."""

from __future__ import annotations

import time
from dataclasses import replace
from datetime import date

from ardor import (
    CalendarEvent,
    DataField,
    DataQuery,
    EventMove,
    Field,
    GridEdit,
    RowChange,
    State,
    TableState,
    TreeItem,
    TreeMove,
    ViewSpec,
    background,
    csv_to_records,
    records_to_csv,
    toast,
)

from .database_samples import BIG_TASKS, EVENTS, FORMULA, PLAN, PLAN_VIEWS, PROJECTS, TASK_QUERY, TASK_VIEWS, WORK
from .database_samples import TASKS as DB_TASKS
from .samples import BOOT_LOG, TASKS, Order, Task, make_orders

PROJECT_FILES = (
    TreeItem(
        "src",
        "src",
        [
            TreeItem("app", "app.py", icon="file"),
            TreeItem("views", "views", [TreeItem("home", "home.py", icon="file")], icon="folder"),
            TreeItem("models", "models.py", icon="file"),
        ],
        icon="folder",
    ),
    TreeItem("tests", "tests", [TreeItem("test_app", "test_app.py", icon="file")], icon="folder"),
    TreeItem("readme", "README.md", icon="file-text"),
)


def _without(items: tuple[TreeItem, ...], node: str) -> tuple[TreeItem, ...]:
    return tuple(replace(i, children=_without(i.children, node)) for i in items if i.id != node)


def _slow_load(node: str) -> str:
    """Stands in for a disk or network read."""
    time.sleep(0.8)
    return node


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
    lazy_open: tuple[str, ...] = ()
    lazy_loading: tuple[str, ...] = ()
    lazy_loaded: tuple[str, ...] = ()
    files: tuple[TreeItem, ...] = PROJECT_FILES
    files_open: tuple[str, ...] = ("src",)
    files_note: str = "Drag a row, or press Alt and an arrow."
    files_made: int = 0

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

    def lazy_toggle(self, node: str, open_: bool) -> None:
        self.lazy_open = (*(n for n in self.lazy_open if n != node), *((node,) if open_ else ()))
        if open_ and node not in self.lazy_loaded and node not in self.lazy_loading:
            self.lazy_loading = (*self.lazy_loading, node)
            background(_slow_load, node, on_done=DataState.lazy_done, key=("lazy-tree", node))

    def lazy_done(self, node: str) -> None:
        self.lazy_loading = tuple(n for n in self.lazy_loading if n != node)
        self.lazy_loaded = (*self.lazy_loaded, node)

    def move_file(self, move: TreeMove) -> None:
        self.files = move.apply(self.files)
        where = "at the end" if move.index is None else f"position {move.index + 1}"
        self.files_note = f"Moved {move.id} under {move.parent or 'the top'}, {where}"

    def file_menu(self, node: str, key: str) -> None:
        if key == "delete":
            self.files = _without(self.files, node)
            self.files_note = f"Deleted {node}"
        elif key == "new":
            self.files_made += 1
            name = f"new-{self.files_made}"
            self.files = TreeMove(name, node, 0).apply((TreeItem(name, f"{name}.py", icon="file"), *self.files))
            self.files_open = (*self.files_open, node)
            self.files_note = f"Added {name}.py to {node}"
        else:
            toast(f"Copied {node}")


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
    lazy_open: tuple[str, ...] = ()
    lazy_loading: tuple[str, ...] = ()
    lazy_loaded: tuple[str, ...] = ()

    def lazy_toggle(self, node: str, open_: bool) -> None:
        self.lazy_open = (*(n for n in self.lazy_open if n != node), *((node,) if open_ else ()))
        if open_ and node not in self.lazy_loaded and node not in self.lazy_loading:
            self.lazy_loading = (*self.lazy_loading, node)
            background(_slow_load, node, on_done=TreeTableState.lazy_done, key=("lazy-treetable", node))

    def lazy_done(self, node: str) -> None:
        self.lazy_loading = tuple(n for n in self.lazy_loading if n != node)
        self.lazy_loaded = (*self.lazy_loaded, node)


class DatabaseState(State):
    """The DataView and EventCalendar demos: the rows, the view and query, what is open."""

    tasks: tuple[dict, ...] = DB_TASKS
    views: tuple[ViewSpec, ...] = TASK_VIEWS
    view: str = "table"
    query: DataQuery = DataQuery()
    query_nested: DataQuery = TASK_QUERY
    csv: Field = Field()
    csv_problems: str = ""
    opened: int | None = None
    showing: bool = False
    big: tuple[dict, ...] = BIG_TASKS
    big_query: DataQuery = DataQuery()
    plan: tuple[dict, ...] = PLAN
    plan_views: tuple[ViewSpec, ...] = PLAN_VIEWS
    plan_view: str = "timeline"
    plan_query: DataQuery = DataQuery()
    plan_opened: int | None = None
    chart_query: DataQuery = DataQuery()
    projects: tuple[dict, ...] = PROJECTS
    work: tuple[dict, ...] = WORK
    formula: Field = Field(FORMULA)
    events: tuple[CalendarEvent, ...] = EVENTS
    week: tuple[CalendarEvent, ...] = EVENTS
    last: str = "Drag an event to another day, or click one."
    event: CalendarEvent | None = None
    event_open: bool = False
    next_event: int = 100

    def change(self, change: RowChange) -> None:
        self.tasks = change.apply(self.tasks)

    def change_big(self, change: RowChange) -> None:
        self.big = change.apply(self.big)

    def delete_big(self, keys: tuple[int, ...]) -> None:
        gone = set(keys)
        self.big = tuple(r for r in self.big if r["id"] not in gone)

    def change_plan(self, change: RowChange) -> None:
        self.plan = change.apply(self.plan)

    def open_plan(self, key: int) -> None:
        self.plan_opened = key

    def add_plan(self, values: dict | None = None) -> None:
        """A new plan row: the table's New button, or the form view's Submit with its typed values."""
        row = {"title": "New step", "status": "To do", "start": None, "end": None, "tags": (), "done": False}
        self.plan = (*self.plan, {**row, **(values or {}), "id": max(r["id"] for r in self.plan) + 1})

    def set_plan_spec(self, spec: ViewSpec) -> None:
        self.plan_views = tuple(spec if v.kind == spec.kind else v for v in self.plan_views)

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
        self.event = event
        self.event_open = True

    def create(self, day: date) -> None:
        event = CalendarEvent(f"e{self.next_event}", "New event", day, color="success")
        self.next_event += 1
        self.events = (*self.events, event)
        self.last = f"Added an event on {day:%a %d %b}"

    def add_task(self, defaults: dict) -> None:
        """A new row; `defaults` holds the board column's value or the calendar day it was added on."""
        row = {**DB_TASKS[0], "id": max(r["id"] for r in self.tasks) + 1, "title": "New task", "due": None}
        self.tasks = (*self.tasks, {**row, "status": "To do", "done": False, "tags": (), **defaults})

    def delete_tasks(self, keys: tuple[int, ...]) -> None:
        self.tasks = tuple(r for r in self.tasks if r["id"] not in keys)

    def set_view_spec(self, spec: ViewSpec) -> None:
        """The columns the user resized, moved, showed or hid: kept in the view."""
        self.views = tuple(spec if v.kind == spec.kind else v for v in self.views)

    def export_csv(self, fields: tuple[DataField, ...]) -> None:
        self.csv = Field(records_to_csv(fields, self.tasks, view=next(v for v in self.views if v.kind == "table")))
        self.csv_problems = ""

    def import_csv(self, fields: tuple[DataField, ...]) -> None:
        rows, problems = csv_to_records(self.csv.value, fields)
        start = max(r["id"] for r in self.tasks) + 1
        base = {**DB_TASKS[0], "title": "", "due": None, "tags": (), "done": False, "status": "To do"}
        self.tasks = (*self.tasks, *({**base, **row, "id": start + i} for i, row in enumerate(rows)))
        self.csv_problems = "; ".join(f"line {line}, {name}: {why}" for line, name, why in problems[:3])
        toast(f"{len(rows)} row(s) imported, {len(problems)} problem(s)")
