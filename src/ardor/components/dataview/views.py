"""The views of a `DataView`: table, board, list, gallery and calendar. Each one draws the same filtered records.

What a view sends back is checked here and handed to the app as a `RowChange`; a view never writes rows itself.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ...effects.effects import confirm, deliver
from ...l10n import t
from ...tree import Node, Text
from ..board import Kanban, KanbanCard, KanbanColumn
from ..content import Badge, _image_src
from ..event_calendar import CalendarEvent, EventCalendar, EventMove
from ..form import Button
from ..grid import DataGrid, GridEdit
from ..groups import Item, ItemGroup
from ..layout import Column
from ..markdown import markdown_escape
from .fields import DataField
from .query import group_records
from .records import Record, RowChange
from .spec import ViewSpec

type Handler = Callable[..., Any]
MAX_LINES = 3  # fields a card or a row shows besides its title


@dataclass(frozen=True, slots=True)
class Ctx:
    """What every view needs: the fields, the records to draw, the view, and what to call on a change or an open."""

    fields: dict[str, DataField]
    recs: list[Record]
    spec: ViewSpec
    title: str
    group: str
    on_change: Handler | None
    on_open: Handler | None
    on_create: Handler | None
    label: str
    on_add: Handler | None = None
    on_delete: Handler | None = None
    on_views: Handler | None = None
    query: Any = None  # the `DataQuery` shown, and `write` takes a new one: the chart view filters through them
    write: Handler | None = None
    week_start: int | None = None  # as given to the `DataView`: `None` follows the locale
    table_rows: Callable[[tuple[str, ...], Callable[[], Any]], Any] = lambda _names, make: make()  # kept by the cache

    def text(self, rec: Record, name: str) -> str:
        return self.fields[name].show(rec.values.get(name))

    def shown_fields(self) -> list[str]:
        """The fields a card or a row lists: the view's own, or the first few that are not the title or the group."""
        skip = {self.title, self.group, self.spec.cover, *self.spec.hidden}
        names = self.spec.fields or tuple(n for n, f in self.fields.items() if n not in skip and not f.hidden)
        return [n for n in names if n != self.title and n not in self.spec.hidden][: MAX_LINES + 1]

    def lines(self, rec: Record) -> list[tuple[str, str]]:
        return [(self.fields[n].title, self.text(rec, n)) for n in self.shown_fields() if self.text(rec, n)]

    @property
    def first_day(self) -> int | None:
        """The week start as the calendar and the timeline count it (0 Sunday ... 6 Saturday)."""
        return None if self.week_start is None else (self.week_start + 1) % 7

    def ids(self) -> dict[str, Any]:
        """The row key by the text the board, gallery and calendar use as an id."""
        return {str(r.key): r.key for r in self.recs}


def _unknown(data: Any, ids: dict[str, Any]) -> Any:
    if not isinstance(data, str) or data not in ids:
        raise ValueError("unknown row")
    return ids[data]


# ---------------------------------------------------------------- table


def _grid_change(edit: GridEdit, ctx: Ctx) -> RowChange:
    cells = []
    for cell in edit.cells:
        field = ctx.fields[cell.key]
        cells.append(RowChange(cell.row, cell.key, field.clean(field.from_grid(cell.value))))
    return dataclasses.replace(cells[0], more=tuple(cells[1:]))


def table_fields(ctx: Ctx) -> list[DataField]:
    """The columns of the table: the fields that are not hidden, in the view's `order` (the rest follow)."""
    spec = ctx.spec
    rank = {name: i for i, name in enumerate(spec.order)}
    visible = [f for f in ctx.fields.values() if not f.hidden and f.name not in spec.hidden]
    return sorted(visible, key=lambda f: rank.get(f.name, len(rank)))


def layout_spec(layout: tuple[tuple[str, int | None], ...], ctx: Ctx) -> ViewSpec:
    """The view after the user moved or resized columns: `layout` is the `(field, width)` list the grid sent. A width
    the field already has by itself is not kept; `None` (a double click on the edge) drops the width of the view."""
    spec = ctx.spec
    widths = spec.width_of
    for name, width in layout:
        if width is None or width == ctx.fields[name].width:
            widths.pop(name, None)
        else:
            widths[name] = width
    moved = tuple(name for name, _ in layout)
    rest = tuple(n for n in (spec.order or tuple(ctx.fields)) if n not in moved)
    return spec.replace(order=(*moved, *rest), widths=widths)


def ask_delete(handler: Handler) -> Handler:
    """The handler of the table's delete: one row goes straight to `handler(state, keys)`, several first ask."""

    def ask(state: Any, keys: tuple[Any, ...]) -> None:
        if len(keys) == 1:
            deliver(handler, keys)
        else:
            confirm(
                t("dataview.delete_rows", count=len(keys)),
                handler,
                value=keys,
                destructive=True,
                yes=t("blocks.delete"),
            )

    return ask


def table_view(ctx: Ctx) -> Node:
    shown = table_fields(ctx)
    widths = ctx.spec.width_of
    rows = ctx.table_rows(
        tuple(f.name for f in shown),
        lambda: tuple({**{f.name: f.grid_value(r.values.get(f.name)) for f in shown}, "id": r.key} for r in ctx.recs),
    )
    columns = [f.grid_column([r.values.get(f.name) for r in ctx.recs]) for f in shown]
    columns = [dataclasses.replace(c, width=widths[c.key]) if c.key in widths else c for c in columns]
    grid = DataGrid(
        rows,
        columns,
        on_edit=ctx.on_change,
        on_open=ctx.on_open,
        on_add=ctx.on_add,
        on_delete=ask_delete(ctx.on_delete) if ctx.on_delete else None,
        on_columns=ctx.on_views,
        label=ctx.label,
        reset=hash(repr(ctx.query)) % 2**32,  # a new search, filter or sort starts at the first row
        key="dv-table",
    )
    if ctx.on_change:
        inner = _clean_of(grid, "edit")
        grid.on("edit", ctx.on_change, clean=lambda d: _grid_change(inner(d), ctx))
    if ctx.on_add:
        grid.on("add", ctx.on_add, clean=lambda d: {})
    if ctx.on_views:
        layout = _clean_of(grid, "columns")
        grid.on("columns", ctx.on_views, clean=lambda d: layout_spec(layout(d), ctx))
    return grid


# ---------------------------------------------------------------- board


def _clean_of(node: Node, event: str) -> Callable[[Any], Any]:
    """The validator a component put on its own event, to run before ours."""
    clean = node.events[event].clean
    if clean is None:
        raise TypeError(f"{event} has no validator")
    return clean


def board_view(ctx: Ctx) -> Node:
    field = ctx.fields[ctx.group]
    values: dict[str, Any] = {}
    columns = []
    for value, label, recs in group_records(ctx.recs, field, always=True):
        column = "" if value is None else str(value)
        values[column] = value
        cards = tuple(
            KanbanCard(str(r.key), ctx.text(r, ctx.title), " · ".join(t for _, t in ctx.lines(r))) for r in recs
        )
        columns.append(KanbanColumn(column, label, cards))
    ids = ctx.ids()
    movable = ctx.on_change if field.editable else None
    board = Kanban(columns, on_move=movable, on_open=ctx.on_open, on_add=ctx.on_add, label=ctx.label, key="dv-board")

    if movable:
        inner = _clean_of(board, "move")
        board.on("move", movable, clean=lambda d: _board_change(inner(d), ids, values, field))
    if ctx.on_open:
        opened = _clean_of(board, "open")
        board.on("open", ctx.on_open, clean=lambda d: ids[opened(d).id])
    if ctx.on_add:
        column = _clean_of(board, "add")
        board.on("add", ctx.on_add, clean=lambda d: {field.name: values[column(d)]})
    return board


def _board_change(move: Any, ids: dict[str, Any], values: dict[str, Any], field: DataField) -> RowChange:
    return RowChange(ids[move.card.id], field.name, field.clean(values[move.column]))


# ---------------------------------------------------------------- list


def row_item(ctx: Ctx, rec: Record) -> Node:
    picks = [n for n in ctx.shown_fields() if ctx.fields[n].type in ("select", "multiselect", "relation")]
    rest = [
        f"{ctx.fields[n].title}: {ctx.text(rec, n)}" for n in ctx.shown_fields() if n not in picks and ctx.text(rec, n)
    ]
    badges = [Badge(ctx.text(rec, n), tone="secondary") for n in picks if ctx.text(rec, n)]
    return Item(
        title=markdown_escape(ctx.text(rec, ctx.title)) or t("whiteboard.untitled"),
        description=markdown_escape(" · ".join(rest)) or None,
        actions=badges,
        size="sm",
        variant="outline",
        on_click=ctx.on_open,
        value=rec.key,
        key=f"row-{rec.key}",
    )


def new_button(ctx: Ctx, defaults: dict[str, Any], key: str) -> Node:
    """The "New" button at the foot of a list, a gallery or a group: `on_add` gets `defaults`, the values the new
    row starts with."""
    return Button("New", icon="plus", variant="ghost", size="sm", key=key).on("click", ctx.on_add, value=defaults)


def list_view(ctx: Ctx) -> Node:
    parts: list[Node] = []
    if ctx.group:
        field = ctx.fields[ctx.group]
        groups = [
            (value, label, recs) for value, label, recs in group_records(ctx.recs, field, always=bool(ctx.on_add))
        ]
    else:
        groups = [(None, "", ctx.recs)]
    for value, label, recs in groups:
        if not recs and not ctx.on_add:
            continue
        if label:
            parts.append(Text(f"{label} · {len(recs)}", muted=True, size="sm", weight="medium", key=f"head-{label}"))
        parts.append(ItemGroup(*[row_item(ctx, r) for r in recs], gap=2, key=f"group-{label}"))
        if ctx.on_add:
            parts.append(new_button(ctx, {ctx.group: value} if ctx.group else {}, f"new-{label}"))
    return Column(*parts, gap=3, pad=1, key="dv-list")


# ---------------------------------------------------------------- gallery


class _Gallery(Node):
    kind = "gallery"


def _cover(ctx: Ctx, rec: Record) -> str:
    src = rec.values.get(ctx.spec.cover) if ctx.spec.cover else None
    if not isinstance(src, str) or not src.strip():
        return ""
    try:
        return _image_src(src, "DataView")
    except ValueError:
        return ""  # a refused address shows the empty cover, not an error page


def gallery_view(ctx: Ctx) -> Node:
    items = [
        {
            "id": str(r.key),
            "title": ctx.text(r, ctx.title) or t("whiteboard.untitled"),
            "cover": _cover(ctx, r),
            "fields": [list(line) for line in ctx.lines(r)[:MAX_LINES]],
        }
        for r in ctx.recs
    ]
    ids = ctx.ids()
    gallery = _Gallery(items=items, openable=True if ctx.on_open else None, label=ctx.label, key="dv-gallery")
    gallery.on("open", ctx.on_open, clean=lambda d: _unknown(d, ids))
    return Column(gallery, new_button(ctx, {}, "dv-new"), gap=3, key="dv-gallery-box") if ctx.on_add else gallery


# ---------------------------------------------------------------- calendar


def calendar_view(ctx: Ctx) -> Node:
    field = ctx.fields[ctx.spec.date]
    dated = [r for r in ctx.recs if r.values.get(field.name) is not None]
    events = tuple(
        CalendarEvent(str(r.key), ctx.text(r, ctx.title) or t("whiteboard.untitled"), r.values[field.name])
        for r in dated
    )
    ids = ctx.ids()
    movable = ctx.on_change if field.editable else None
    cal = EventCalendar(
        events,
        on_move=movable,
        on_open=ctx.on_open,
        on_create=ctx.on_create or ctx.on_add,
        first_day=ctx.first_day,
        label=ctx.label,
        key="dv-calendar",
    )
    if movable:
        moved = _clean_of(cal, "move")
        cal.on("move", movable, clean=lambda d: _calendar_change(moved(d), ids, field))
    if ctx.on_open:
        opened = _clean_of(cal, "open")
        cal.on("open", ctx.on_open, clean=lambda d: ids[opened(d).id])
    if ctx.on_add and not ctx.on_create:
        day = _clean_of(cal, "create")
        cal.on("create", ctx.on_add, clean=lambda d: {field.name: day(d)})
    return cal


def _calendar_change(move: EventMove, ids: dict[str, Any], field: DataField) -> RowChange:
    return RowChange(ids[move.event.id], field.name, field.clean(move.start))


VIEWS: dict[str, Callable[[Ctx], Node]] = {
    "table": table_view,
    "board": board_view,
    "list": list_view,
    "gallery": gallery_view,
    "calendar": calendar_view,
}
