"""DataTable: the shadcn/ui data table, ready-made, on top of the virtual `Table`.

Filter, sort, visible columns, selection and page live in a `TableState` inside the app state;
the filtered and sorted rows are computed here, in Python. The JS only draws.
"""

from __future__ import annotations

import dataclasses
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from ..l10n import pick, t
from ..state import read_path
from ..tree import Setter, Text, bind
from .data import Handler, Table, TableColumn
from .form import Button, Input
from .layout import Column, Row, Spacer
from .overlay import DropdownMenu, MenuEntry, MenuItem

CACHE_SIZE = 8


@dataclass(frozen=True, slots=True)
class TableState:
    """State of a `DataTable`: `Orders.table = TableState()` and `DataTable(rows, cols, state=Orders.table)`.

    `selected` holds the position (in `rows`) of each ticked row; `sort` is `(column, descending)`;
    `order` is the column order after dragging; `filters` has one `(column, text)` per filtered column
    and `picks`, one `(column, ticked values)`.
    """

    query: str = ""
    sort: tuple[str, bool] | None = None
    hidden: tuple[str, ...] = ()
    order: tuple[str, ...] = ()
    filters: tuple[tuple[str, str], ...] = ()
    picks: tuple[tuple[str, tuple[str, ...]], ...] = ()
    selected: tuple[int, ...] = ()
    page: int = 1


@dataclass(frozen=True, slots=True)
class _View:
    """Filtered and sorted rows: `order` has the original position of all; `rows`/`ids`, only those of the page."""

    rows: tuple[Any, ...]
    ids: tuple[int, ...]
    order: tuple[int, ...]
    pages: int
    page: int


_cache: dict[tuple[Any, ...], tuple[Any, _View]] = {}


def _order_key(value: Any) -> tuple[int, Any, str]:
    if value is None:
        return (1, 0, "")  # empties always last
    if isinstance(value, (int, float)):
        return (0, value, "")
    return (0, 0, str(value).casefold())


def _searched(rows: tuple[Any, ...], cols: tuple[TableColumn, ...], query: str) -> list[int]:
    """Positions of the rows whose searchable columns (none marked = all) contain `query`."""
    order = list(range(len(rows)))
    if not query:
        return order
    needle = query.casefold()
    fields = [(i, c) for i, c in enumerate(cols) if c.searchable] or list(enumerate(cols))
    return [n for n in order if any(needle in c.text(c.raw(rows[n], i)).casefold() for i, c in fields)]


def _order(rows: tuple[Any, ...], cols: tuple[TableColumn, ...], state: TableState) -> list[int]:
    order = _searched(rows, cols, state.query)
    by_name = {col.name: (i, col) for i, col in enumerate(cols)}
    for name, text in state.filters:
        if name in by_name and text:
            i, col = by_name[name]
            needle = text.casefold()
            order = [n for n in order if needle in col.text(col.raw(rows[n], i)).casefold()]
    for name, values in state.picks:
        if name in by_name and values:
            i, col = by_name[name]
            wanted = set(values)
            order = [n for n in order if col.text(col.raw(rows[n], i)) in wanted]
    if state.sort is not None and state.sort[0] in by_name:
        i, col = by_name[state.sort[0]]
        order.sort(key=lambda n: _order_key(col.raw(rows[n], i)), reverse=state.sort[1])
    return order


def _view(rows: tuple[Any, ...], cols: tuple[TableColumn, ...], state: TableState, page_size: int | None) -> _View:
    """Compute (and keep) the current page; the same rows object keeps the table `version` stable."""
    names = tuple(c.name for c in cols)
    key = (id(rows), state.query, state.sort, state.filters, state.picks, state.page, page_size, names)
    hit = _cache.get(key)
    if hit is not None:
        return hit[1]
    order = _order(rows, cols, state)
    pages = max(1, -(-len(order) // page_size)) if page_size else 1
    page = max(1, min(state.page, pages))
    chosen = order[(page - 1) * page_size : page * page_size] if page_size else order
    view = _View(tuple(rows[n] for n in chosen), tuple(chosen), tuple(order), pages, page)
    if len(_cache) >= CACHE_SIZE:
        _cache.pop(next(iter(_cache)))
    _cache[key] = (rows, view)  # keep `rows` so id() is not reused by another object
    return view


_facet_cache: dict[tuple[Any, ...], tuple[Any, dict[str, list[tuple[str, int]]]]] = {}
MAX_FACETS = 50  # a column with more distinct values than this lists no options in the menu (search only)


def _facets(rows: tuple[Any, ...], cols: tuple[TableColumn, ...]) -> dict[str, list[tuple[str, int]]]:
    """The values of each column and in how many rows they appear, most common to rarest. Cached by `rows`."""
    key = (id(rows), tuple(c.name for c in cols))
    hit = _facet_cache.get(key)
    if hit is not None:
        return hit[1]
    found: dict[str, list[tuple[str, int]]] = {}
    for i, col in enumerate(cols):
        counts = Counter(col.text(col.raw(row, i)) for row in rows)
        if len(counts) <= MAX_FACETS:
            found[col.name] = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0].casefold()))
    if len(_facet_cache) >= CACHE_SIZE:
        _facet_cache.pop(next(iter(_facet_cache)))
    _facet_cache[key] = (rows, found)  # keep `rows` so id() is not reused by another object
    return found


def _count_text(picked: int, total: int, select: bool) -> str:
    return t("table.selected_count", picked=picked, count=total) if select else t("table.count", count=total)


class DataTable(Column):
    """Full data table: filter, column menu, sorting, selection, footer and pagination.

    Each column header opens a menu (ascending, descending, search only in that column, move, hide);
    press and drag a header to move the column.

    `DataTable(Dash.orders, [TableColumn("name", "Customer", sortable=True)], state=Dash.table, page_size=10)`

    `state` is a `TableState` field of the state. Without `page_size` the table scrolls (virtual); with it, it
    paginates.
    `actions` adds a ⋯ menu per row (the handler receives the row); `on_pick` receives the clicked row.
    """

    def __init__(
        self,
        rows: Iterable[Any],
        columns: Iterable[TableColumn],
        *,
        state: Any,
        page_size: int | None = None,
        select: bool = True,
        actions: Iterable[MenuEntry] = (),
        on_pick: Handler | None = None,
        placeholder: str | None = None,
        label: str | None = None,
        row_height: int = 44,
        **props: Any,
    ) -> None:
        current, setter = bind(state, kind="DataTable")
        if not isinstance(setter, Setter) or not isinstance(current, TableState):
            raise TypeError("DataTable needs a TableState field of the state: state=Dash.table")
        data = rows if isinstance(rows, tuple) else tuple(rows)
        cols = tuple(columns)
        view = _view(data, cols, current, page_size)
        picked = set(current.selected)
        update = _updater(setter)
        key = props.get("key")

        def toggle_row(state: Any, row_id: int, on: bool) -> None:
            update(state, lambda ts: {"selected": _marked(ts.selected, (row_id,), on)})

        def toggle_all(state: Any, on: bool) -> None:
            update(state, lambda ts: {"selected": _marked(ts.selected, view.ids, on)})

        table = Table(
            view.rows,
            cols,
            sort=current.sort,
            on_sort=lambda state, col, desc: update(state, lambda ts: {"sort": (col, desc), "page": 1}),
            on_pick=on_pick,
            ids=view.ids,
            checked=[n for n in view.ids if n in picked] if select else None,
            on_check=toggle_row if select else None,
            on_check_all=toggle_all if select else None,
            actions=actions,
            hidden=current.hidden,
            order=current.order,
            on_reorder=lambda state, name, target: update(state, lambda ts: _moved(cols, ts, name, target)),
            filters=dict(current.filters),
            on_filter=lambda state, name, text: update(state, lambda ts: _filtered(ts, name, text)),
            on_hide=lambda state, name: update(state, lambda ts: _toggled(cols, ts, name)),
            facets=_facets(data, cols),
            picks=dict(current.picks),
            on_picks=lambda state, name, values: update(state, lambda ts: _picked(ts, name, values)),
            row_height=row_height,
            fit=bool(page_size),
            label=pick(label, "table.label"),
            key=f"{key}-table" if key else None,
        )
        super().__init__(
            Row(
                Input(
                    current.query,
                    placeholder=pick(placeholder, "table.filter_default"),
                    icon="search",
                    width="20rem",
                    key=f"{key}-filter" if key else None,
                    on_change=lambda state, text: update(state, lambda ts: {"query": str(text), "page": 1}),
                ),
                Spacer(),
                _columns_menu(_arranged(cols, current.order), current.hidden, update),
                align="center",
            ),
            table,
            _footer(len(picked.intersection(view.order)), len(view.order), select, view, update),
            gap=3,
            **props,
        )


def _marked(selected: tuple[int, ...], ids: Iterable[int], on: bool) -> tuple[int, ...]:
    chosen = set(selected)
    chosen = chosen | set(ids) if on else chosen - set(ids)
    return tuple(sorted(chosen))


def _updater(setter: Setter) -> Callable[[Any, Callable[[TableState], dict[str, Any]]], None]:
    """Read the draft `TableState` at event time and write the changed copy."""

    def update(state: Any, changes: Callable[[TableState], dict[str, Any]]) -> None:
        current = read_path(state, setter.path)
        setter(state, dataclasses.replace(current, **changes(current)))

    return update


def _arranged(cols: tuple[TableColumn, ...], order: tuple[str, ...]) -> tuple[TableColumn, ...]:
    rank = {name: position for position, name in enumerate(order)}
    return tuple(sorted(cols, key=lambda col: rank.get(col.name, len(rank))))


def _moved(cols: tuple[TableColumn, ...], ts: TableState, name: str, target: str) -> dict[str, Any]:
    """Column `name` takes the place of `target`; the others slide over."""
    names = [col.name for col in _arranged(cols, ts.order)]
    if name == target or name not in names or target not in names:
        return {}
    at = names.index(target)
    names.remove(name)
    names.insert(at, name)
    return {"order": tuple(names)}


def _filtered(ts: TableState, name: str, text: str) -> dict[str, Any]:
    others = tuple(pair for pair in ts.filters if pair[0] != name)
    return {"filters": (*others, (name, text)) if text else others, "page": 1}


def _picked(ts: TableState, name: str, values: tuple[str, ...]) -> dict[str, Any]:
    others = tuple(pair for pair in ts.picks if pair[0] != name)
    return {"picks": (*others, (name, values)) if values else others, "page": 1}


def _toggled(cols: tuple[TableColumn, ...], ts: TableState, name: str) -> dict[str, Any]:
    """Show or hide a column; the last visible one does not go."""
    if name in ts.hidden:
        return {"hidden": tuple(h for h in ts.hidden if h != name)}
    visible = [c.name for c in cols if c.name not in ts.hidden]
    return {} if visible == [name] else {"hidden": (*ts.hidden, name)}


def _columns_menu(cols: tuple[TableColumn, ...], hidden: tuple[str, ...], update: Any) -> DropdownMenu:
    def toggle(state: Any, name: str) -> None:
        if name in {c.name for c in cols}:
            update(state, lambda ts: _toggled(cols, ts, name))

    items = [MenuItem(c.label, toggle, value=c.name, icon="check" if c.name not in hidden else None) for c in cols]
    return DropdownMenu(t("table.columns"), items=items, trigger_icon="columns-3")


def _footer(picked: int, total: int, select: bool, view: _View, update: Any) -> Row:
    def go(state: Any, step: int) -> None:
        update(state, lambda ts: {"page": max(1, min(view.page + step, view.pages))})

    paged = view.pages > 1
    return Row(
        Text(_count_text(picked, total, select), muted=True),
        Spacer(),
        Text(t("table.page", at=view.page, total=view.pages), muted=True) if paged else None,
        Button(t("common.previous"), on_click=go, value=-1, variant="outline", size="sm", disabled=view.page <= 1)
        if paged
        else None,
        Button(t("common.next"), on_click=go, value=1, variant="outline", size="sm", disabled=view.page >= view.pages)
        if paged
        else None,
        align="center",
    )
