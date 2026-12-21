"""DataView: one set of rows shown through switchable views (table, board, list, gallery, calendar) with a shared
toolbar of search, filter, sort and group. The filtering is plain Python (`dataview_query`), so every view draws
the same rows."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import date
from typing import Any

from ..tree import Node, Text, bind
from .dataview_fields import DataField, check_fields
from .dataview_filters import filter_popover
from .dataview_query import MAX_SEARCH, DataQuery, check_query, shown
from .dataview_records import records
from .dataview_views import VIEW_ICONS, VIEWS, Ctx, ViewSpec, groupable
from .form import Button, Input, ToggleGroup
from .layout import Column, Row
from .pickers import Select

type Handler = Callable[..., Any]

_ASC, _DESC = "arrow-up", "arrow-down"


def _text(data: Any) -> str:
    if not isinstance(data, str) or len(data) > MAX_SEARCH:
        raise ValueError("invalid search text")
    return data


def _kind(data: Any, specs: Mapping[str, ViewSpec]) -> str:
    if not isinstance(data, str) or data not in specs:
        raise ValueError("unknown view")
    return data


def _name(data: Any, allowed: Iterable[str]) -> str:
    """A field name sent by the page: one of `allowed`, or empty."""
    if data != "" and (not isinstance(data, str) or data not in allowed):
        raise ValueError("unknown field")
    return data


def _sort_controls(q: DataQuery, by_name: dict[str, DataField], write: Handler) -> list[Node]:
    names = [n for n, f in by_name.items() if f.type != "relation" or not f.many]
    options = [("", "Default order"), *((n, by_name[n].title) for n in names)]
    pick = Select(q.sort, options, size="sm", placeholder="Sort by", tooltip="Sort by", key="dv-sort")
    pick.on("change", write, clean=lambda v: q.replace(sort=_name(v, names)))
    flip = Button(
        "",
        icon=_DESC if q.desc else _ASC,
        variant="outline",
        size="sm",
        key="dv-desc",
        tooltip="Descending" if q.desc else "Ascending",
        disabled=not q.sort or None,
    )
    flip.on("click", write, value=q.replace(desc=not q.desc))
    return [pick, flip]


def _group_control(q: DataQuery, by_name: dict[str, DataField], spec: ViewSpec, write: Handler) -> Node:
    names = [n for n, f in by_name.items() if groupable(f)]
    options = [] if spec.kind == "board" else [("", "No groups")]
    options += [(n, by_name[n].title) for n in names]
    pick = Select(
        q.group or spec.group_by, options, size="sm", placeholder="Group by", tooltip="Group by", key="dv-group"
    )
    pick.on(
        "change",
        write,
        clean=lambda v: q.replace(group=_name(v, names) or ("" if spec.kind != "board" else spec.group_by)),
    )
    return pick


def _search(q: DataQuery, write: Handler) -> Node:
    box = Input(
        q.search, placeholder="Search", icon="search", clearable=True, debounce=250, width="13rem", key="dv-search"
    )
    box.on("change", write, clean=lambda t: q.replace(search=_text(t)))
    return box


class DataView(Column):
    """Rows of a database shown through views you switch between, over one shared search, filter and sort.

    ```
    DataView(
        s.tasks,
        [
            DataField("title"),
            DataField("status", type="select", options=("To do", "Done")),
            DataField("due", type="date"),
        ],
        views=[ViewSpec("table"), ViewSpec("board", group_by="status"), ViewSpec("calendar", date="due")],
        view=Tasks.view,
        query=Tasks.query,
        on_change=Tasks.change,
    )
    ```

    `rows` are dicts or objects with a unique `row_key` field (default `id`); `fields` are `DataField`s; `views` are
    `ViewSpec`s, one per kind. `view` is the id (the kind) of the one shown and `query` a `DataQuery` (search, filters,
    sort, group): bind them to state fields (`Tasks.view`) or pass the current value with `on_view(state, kind)` and
    `on_query(state, query)`. Without a way to write them the toolbar is left out. `title` is the field every card
    and row uses as its name (default: the first text field).

    `on_change(state, change)` receives a `RowChange` (row key, field, value) already checked against the field,
    from a table edit, a card dragged to another board column or an event dragged to another day; the handler writes
    `change.apply(rows)`. Without it nothing is editable. `on_open(state, key)` receives the key of a row opened
    from a card, a list row, a calendar event or the table's row menu (right click, or Alt+Enter), to show it in a
    `Sheet` or `Dialog`. `on_create(state, day)` runs when an empty calendar day is clicked.
    """

    def __init__(
        self,
        rows: Iterable[Any],
        fields: Sequence[DataField],
        *,
        views: Sequence[ViewSpec] = (ViewSpec("table"),),
        view: Any = None,
        query: Any = None,
        row_key: str = "id",
        title: str | None = None,
        on_change: Handler | None = None,
        on_open: Handler | None = None,
        on_create: Callable[[Any, date], Any] | None = None,
        on_view: Handler | None = None,
        on_query: Handler | None = None,
        label: str = "Database",
        **props: Any,
    ) -> None:
        by_name = check_fields(fields)
        specs: dict[str, ViewSpec] = {v.kind: v for v in views}
        if not views or len(specs) != len(views):
            raise ValueError("DataView needs views, at most one of each kind")
        for spec in views:
            spec.check(by_name)
        name = title or next((f.name for f in fields if f.type == "text"), fields[0].name)
        if name not in by_name:
            raise ValueError(f"title field {name!r} is not one of the fields")
        current, set_view = bind(view, kind="DataView")
        spec = specs.get(current) or views[0]
        q, set_query = bind(query, kind="DataView")
        q = q if isinstance(q, DataQuery) else DataQuery()
        check_query(q, by_name, [n for n, f in by_name.items() if groupable(f)])
        write = on_query or set_query
        recs = shown(records(rows, fields, row_key), by_name, q)
        ctx = Ctx(by_name, recs, spec, name, q.group or spec.group_by, on_change, on_open, on_create, label)
        parts: list[Node] = []
        if len(views) > 1 and (set_view or on_view):
            opts = [(v.kind, v.title, VIEW_ICONS[v.kind]) for v in views]
            tabs = ToggleGroup(spec.kind, opts, required=True, tooltip="View", key="dv-views")
            parts.append(tabs.on("change", on_view or set_view, clean=lambda raw: _kind(raw, specs)))
        if write:
            parts += [_search(q, write), filter_popover(q, by_name, write), *_sort_controls(q, by_name, write)]
            if spec.kind in ("board", "list"):
                parts.append(_group_control(q, by_name, spec, write))
        body: list[Node] = [VIEWS[spec.kind](ctx)]
        if not recs:
            body.append(Text("No rows match.", muted=True, size="sm", key="dv-empty"))
        bar = [Row(*parts, gap=2, wrap=True, align="center", key="dv-toolbar")] if parts else []
        super().__init__(*bar, *body, gap=3, **props)
