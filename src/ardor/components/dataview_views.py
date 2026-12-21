"""The views of a `DataView`: table, board, list, gallery and calendar. Each one draws the same filtered records.

What a view sends back is checked here and handed to the app as a `RowChange`; a view never writes rows itself.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from ..tree import Node, Text
from .board import Kanban, KanbanCard, KanbanColumn
from .content import Badge, _image_src
from .dataview_fields import DataField
from .dataview_query import group_records
from .dataview_records import Record, RowChange
from .event_calendar import CalendarEvent, EventCalendar, EventMove
from .grid import DataGrid, GridEdit
from .groups import Item, ItemGroup
from .layout import Column

type Handler = Callable[..., Any]
type ViewKind = Literal["table", "board", "list", "gallery", "calendar"]

VIEW_ICONS = {"table": "table", "board": "kanban", "list": "list", "gallery": "layout-grid", "calendar": "calendar"}
MAX_LINES = 3  # fields a card or a row shows besides its title


@dataclass(frozen=True, slots=True)
class ViewSpec:
    """One way to show the rows of a `DataView`. `kind` is `table`, `board`, `list`, `gallery` or `calendar`.

    `group_by`: the select (or single relation) field that makes the board columns, and the list groups (a list may
    leave it empty). `cover`: the field with the image of a gallery card. `date`: the date field of the calendar.
    `fields`: the fields a card or a row shows besides the title (default: the first few). `label` names the tab.
    """

    kind: ViewKind
    label: str | None = None
    group_by: str = ""
    cover: str = ""
    date: str = ""
    fields: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.kind not in VIEW_ICONS:
            raise ValueError(f"unknown view {self.kind!r}; use {', '.join(VIEW_ICONS)}")
        object.__setattr__(self, "fields", tuple(self.fields))

    @property
    def title(self) -> str:
        return self.label or self.kind.capitalize()

    def check(self, by_name: dict[str, DataField]) -> None:
        """`ValueError` if the view needs a field the data does not have or that does not fit."""
        for name in (self.group_by, self.cover, self.date, *self.fields):
            if name and name not in by_name:
                raise ValueError(f"view {self.kind!r} uses an unknown field {name!r}")
        if self.group_by and not groupable(by_name[self.group_by]):
            raise ValueError(
                f"view {self.kind!r}: cannot group by {self.group_by!r} (use a select or a single relation)"
            )
        if self.kind == "board" and not self.group_by:
            raise ValueError("a board view needs group_by=")
        if self.kind == "calendar" and (not self.date or by_name[self.date].type != "date"):
            raise ValueError("a calendar view needs date= with a date field")


def groupable(field: DataField) -> bool:
    return field.type == "select" or (field.type == "relation" and not field.many)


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

    def text(self, rec: Record, name: str) -> str:
        return self.fields[name].show(rec.values.get(name))

    def shown_fields(self) -> list[str]:
        """The fields a card or a row lists: the view's own, or the first few that are not the title or the group."""
        skip = {self.title, self.group, self.spec.cover}
        names = self.spec.fields or tuple(n for n, f in self.fields.items() if n not in skip and not f.hidden)
        return [n for n in names if n != self.title][: MAX_LINES + 1]

    def lines(self, rec: Record) -> list[tuple[str, str]]:
        return [(self.fields[n].title, self.text(rec, n)) for n in self.shown_fields() if self.text(rec, n)]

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


def table_view(ctx: Ctx) -> Node:
    shown = [f for f in ctx.fields.values() if not f.hidden]
    rows = [{**{f.name: f.grid_value(r.values.get(f.name)) for f in shown}, "id": r.key} for r in ctx.recs]
    grid = DataGrid(
        rows,
        [f.grid_column([r.values.get(f.name) for r in ctx.recs]) for f in shown],
        on_edit=ctx.on_change,
        on_open=ctx.on_open,
        label=ctx.label,
        key="dv-table",
    )
    if ctx.on_change:
        inner = grid.events["edit"].clean or (lambda d: d)
        grid.on("edit", ctx.on_change, clean=lambda d: _grid_change(inner(d), ctx))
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
    board = Kanban(columns, on_move=movable, on_open=ctx.on_open, label=ctx.label, key="dv-board")

    if movable:
        inner = _clean_of(board, "move")
        board.on("move", movable, clean=lambda d: _board_change(inner(d), ids, values, field))
    if ctx.on_open:
        opened = _clean_of(board, "open")
        board.on("open", ctx.on_open, clean=lambda d: ids[opened(d).id])
    return board


def _board_change(move: Any, ids: dict[str, Any], values: dict[str, Any], field: DataField) -> RowChange:
    return RowChange(ids[move.card.id], field.name, field.clean(values[move.column]))


# ---------------------------------------------------------------- list


def _item(ctx: Ctx, rec: Record) -> Node:
    picks = [n for n in ctx.shown_fields() if ctx.fields[n].type in ("select", "multiselect", "relation")]
    rest = [
        f"{ctx.fields[n].title}: {ctx.text(rec, n)}" for n in ctx.shown_fields() if n not in picks and ctx.text(rec, n)
    ]
    badges = [Badge(ctx.text(rec, n), tone="secondary") for n in picks if ctx.text(rec, n)]
    return Item(
        title=ctx.text(rec, ctx.title) or "Untitled",
        description=" · ".join(rest) or None,
        actions=badges,
        size="sm",
        variant="outline",
        on_click=ctx.on_open,
        value=rec.key,
        key=f"row-{rec.key}",
    )


def list_view(ctx: Ctx) -> Node:
    parts: list[Node] = []
    groups = (
        [(label, recs) for _, label, recs in group_records(ctx.recs, ctx.fields[ctx.group])]
        if ctx.group
        else [("", ctx.recs)]
    )
    for label, recs in groups:
        if not recs:
            continue
        if label:
            parts.append(Text(f"{label} · {len(recs)}", muted=True, size="sm", weight="medium", key=f"head-{label}"))
        parts.append(ItemGroup(*[_item(ctx, r) for r in recs], key=f"group-{label}"))
    return Column(*parts, gap=3, key="dv-list")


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
            "title": ctx.text(r, ctx.title) or "Untitled",
            "cover": _cover(ctx, r),
            "fields": [list(line) for line in ctx.lines(r)[:MAX_LINES]],
        }
        for r in ctx.recs
    ]
    ids = ctx.ids()
    gallery = _Gallery(items=items, openable=True if ctx.on_open else None, label=ctx.label, key="dv-gallery")
    gallery.on("open", ctx.on_open, clean=lambda d: _unknown(d, ids))
    return gallery


# ---------------------------------------------------------------- calendar


def calendar_view(ctx: Ctx) -> Node:
    field = ctx.fields[ctx.spec.date]
    dated = [r for r in ctx.recs if r.values.get(field.name) is not None]
    events = tuple(CalendarEvent(str(r.key), ctx.text(r, ctx.title) or "Untitled", r.values[field.name]) for r in dated)
    ids = ctx.ids()
    movable = ctx.on_change if field.editable else None
    cal = EventCalendar(
        events,
        on_move=movable,
        on_open=ctx.on_open,
        on_create=ctx.on_create,
        label=ctx.label,
        key="dv-calendar",
    )
    if movable:
        moved = _clean_of(cal, "move")
        cal.on("move", movable, clean=lambda d: _calendar_change(moved(d), ids, field))
    if ctx.on_open:
        opened = _clean_of(cal, "open")
        cal.on("open", ctx.on_open, clean=lambda d: ids[opened(d).id])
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
