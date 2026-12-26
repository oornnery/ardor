"""DataView: one set of rows shown through switchable views (table, board, list, gallery, calendar) with a shared
toolbar of search, filter, sort and group. The filtering is plain Python (`dataview_query`), so every view draws
the same rows."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import date
from typing import Any

from ...l10n import pick, t
from ...tree import Node, Text, bind
from ..form import Input, ToggleGroup
from ..layout import Column, Row
from ..pickers import Select
from .cache import read
from .chart import chart_view
from .columns import properties_popover
from .conditions import effective_kind
from .dates import first_weekday
from .fields import DataField, check_fields
from .filters import filter_popover
from .form import form_view
from .query import MAX_SEARCH, DataQuery, check_query, shown
from .sort_ui import sort_popover
from .spec import VIEW_ICONS, ViewSpec, groupable
from .timeline import timeline_view
from .views import VIEWS as BASE_VIEWS
from .views import Ctx

type Handler = Callable[..., Any]
VIEWS = {**BASE_VIEWS, "timeline": timeline_view, "form": form_view, "chart": chart_view}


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


def _group_control(q: DataQuery, by_name: dict[str, DataField], spec: ViewSpec, write: Handler) -> Node:
    names = [n for n, f in by_name.items() if groupable(f)]
    options = [] if spec.kind == "board" else [("", t("dataview.no_groups"))]
    options += [(n, by_name[n].title) for n in names]
    pick = Select(
        q.group or spec.group_by,
        options,
        size="sm",
        placeholder=t("dataview.group_by"),
        tooltip=t("dataview.group_by"),
        key="dv-group",
    )
    pick.on(
        "change",
        write,
        clean=lambda v: q.replace(group=_name(v, names) or ("" if spec.kind != "board" else spec.group_by)),
        echo=True,
    )
    return pick


def _search(q: DataQuery, write: Handler) -> Node:
    box = Input(
        q.search,
        placeholder=t("common.search"),
        icon="search",
        clearable=True,
        debounce=250,
        width="13rem",
        key="dv-search",
    )
    box.on("change", write, clean=lambda t: q.replace(search=_text(t)), echo="leave")
    return box


def _view_specs(
    views: Sequence[ViewSpec], by_name: dict[str, DataField], on_add: Handler | None
) -> dict[str, ViewSpec]:
    """The views by kind, each checked against the fields."""
    specs: dict[str, ViewSpec] = {v.kind: v for v in views}
    if not views or len(specs) != len(views):
        raise ValueError("DataView needs views, at most one of each kind")
    for spec in views:
        spec.check(by_name)
    if "form" in specs and on_add is None:
        raise ValueError("a form view needs on_add=")
    return specs


def _title_field(title: str | None, fields: Sequence[DataField], by_name: dict[str, DataField]) -> str:
    name = title or next((f.name for f in fields if f.type == "text"), fields[0].name)
    if name not in by_name:
        raise ValueError(f"title field {name!r} is not one of the fields")
    return name


def _toolbar(
    ctx: Ctx,
    views: Sequence[ViewSpec],
    specs: Mapping[str, ViewSpec],
    records: Sequence[Any],
    *,
    switch: Handler | None,
) -> list[Node]:
    """View tabs, search, filter, sort, group and properties: each only if there is a way to write it."""
    by_name, spec, q, write, on_views = ctx.fields, ctx.spec, ctx.query, ctx.write, ctx.on_views
    parts: list[Node] = []
    if len(views) > 1 and switch:
        opts = [(v.kind, v.title, VIEW_ICONS[v.kind]) for v in views]
        tabs = ToggleGroup(spec.kind, opts, required=True, tooltip=t("calendar.view"), key="dv-views")
        parts.append(tabs.on("change", switch, clean=lambda raw: _kind(raw, specs), echo=True))
    if write:
        kinds = {n: effective_kind(f, (r.values.get(n) for r in records)) for n, f in by_name.items()}
        parts += [_search(q, write), filter_popover(q, by_name, kinds, write), sort_popover(q, by_name, write)]
        if spec.kind in ("board", "list", "timeline"):
            parts.append(_group_control(q, by_name, spec, write))
    if on_views:
        parts.append(properties_popover(spec, by_name, ctx.title, on_views))
    return parts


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

    `on_add(state, defaults)` adds a row: the table and the list or gallery get a "New" row, each board column a
    "New" button and, when there is no `on_create`, an empty calendar day adds there. `defaults` is a dict of the
    fields the new row starts with (the board column's value, the calendar day; `{}` elsewhere). The handler may take
    only `state`. `on_delete(state, keys)` receives the keys of the rows deleted from the table (Delete on ticked
    rows, or the row menu); with more than one row the table first asks to confirm.

    `on_views(state, spec)` receives the `ViewSpec` the user changed (columns resized, moved, shown or hidden), for
    the app to keep in its `views`; with it the toolbar has a "Properties" menu. `week_start` is the weekday a week
    begins on (0 Monday ... 6 Sunday) in the date filters, the charts, the timeline and the calendar; left out, it is
    the one of the app's locale (one that says nothing: Monday, and Sunday in the calendar).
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
        on_add: Handler | None = None,
        on_delete: Handler | None = None,
        on_view: Handler | None = None,
        on_views: Handler | None = None,
        on_query: Handler | None = None,
        week_start: int | None = None,
        label: str | None = None,
        **props: Any,
    ) -> None:
        by_name = check_fields(fields)
        specs = _view_specs(views, by_name, on_add)
        name = _title_field(title, fields, by_name)
        current, set_view = bind(view, kind="DataView")
        spec = specs.get(current) or views[0]
        if name in spec.hidden:
            raise ValueError(f"the title field {name!r} cannot be hidden")
        q, set_query = bind(query, kind="DataView")
        q = q if isinstance(q, DataQuery) else DataQuery()
        check_query(q, by_name, [n for n, f in by_name.items() if groupable(f)])
        write = on_query or set_query
        kept = read(rows, fields, row_key)
        every = kept.records
        week = first_weekday(week_start)
        view_key = (q, week)
        recs = kept.last(
            "shown",
            view_key,
            lambda: shown(every, by_name, q, week_start=week, texts=kept.texts(by_name) if q.search else None),
        )
        ctx = Ctx(
            by_name,
            recs,
            spec,
            name,
            q.group or spec.group_by,
            on_change,
            on_open,
            on_create,
            pick(label, "dataview.label"),
            on_add=on_add,
            on_delete=on_delete,
            on_views=on_views,
            query=q,
            write=write,
            week_start=week_start,
            table_rows=lambda names, make: kept.last("table", (view_key, names), make),
        )
        parts = _toolbar(ctx, views, specs, every, switch=on_view or set_view)
        body: list[Node] = [VIEWS[spec.kind](ctx)]
        if not recs:
            body.append(Text(t("dataview.no_rows"), muted=True, size="sm", key="dv-empty"))
        bar = [Row(*parts, gap=2, wrap=True, align="center", key="dv-toolbar")] if parts else []
        super().__init__(*bar, *body, gap=3, **props)
