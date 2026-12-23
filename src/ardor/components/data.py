"""Data: virtual table (slices from Python), list, pagination and log.

The rows of a `Table` never go into the tree: they stay in `node.data`, and the JS asks only for the visible ones with
`UI.transport.rows(id, start, end)`. `slice_rows` returns `{"rows": [dict per column], "count": n}`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from ..icons import icon_svg
from ..l10n import format_date, format_datetime, format_money, format_number, format_percent, pick
from ..tree import UNSET, Args, Node, Text, bind, coerce, current_builder
from .content import Tone
from .layout import _clean_scroll
from .overlay import MenuEntry, MenuItem, _menu_data, _tag

type Handler = Callable[..., Any]
type Align = Literal["left", "center", "right"]


def _date(value: Any) -> str:
    return format_date(value) if hasattr(value, "strftime") else str(value)


def _datetime(value: Any) -> str:
    return format_datetime(value) if hasattr(value, "strftime") else str(value)


# shortcuts of `TableColumn(format=...)`, in the app's locale; a value that does not match the format shows as text
FORMATS: dict[str, Callable[[Any], str]] = {
    "number": format_number,
    "money": format_money,
    "percent": format_percent,
    "date": _date,
    "datetime": _datetime,
}
_NUMERIC = frozenset({"number", "money", "percent"})


@dataclass(frozen=True, slots=True)
class TableColumn:
    """`Table` column. `name` is the row key (or the index, if the row is a tuple).

    `format` is a shortcut (`"number"`, `"money"`, `"percent"`, `"date"`, `"datetime"`) or a function from value
    to text; numbers go right. `badge` (map value -> tone, or function) shows the value in a `Badge`.
    `searchable` marks the columns the `DataTable` filter looks at (none marked = all).
    """

    name: str
    label: str
    width: str | int | None = None
    align: Align | None = None
    sortable: bool = False
    format: str | Callable[[Any], Any] | None = None
    badge: Mapping[Any, Tone] | Callable[[Any], Tone] | None = None
    searchable: bool = False

    def __post_init__(self) -> None:
        if isinstance(self.format, str) and self.format not in FORMATS:
            raise ValueError(f"unknown format {self.format!r}; use {', '.join(FORMATS)} or a function")

    def to_json(self) -> dict[str, Any]:
        align = self.align or ("right" if self.format in _NUMERIC else "left")
        out: dict[str, Any] = {"name": self.name, "label": self.label, "align": align, "sortable": self.sortable}
        if self.width is not None:
            out["width"] = self.width
        return out

    def raw(self, row: Any, index: int) -> Any:
        """Raw cell value; `index` is the column position (for tuple rows)."""
        if isinstance(row, dict):
            return row.get(self.name)
        if isinstance(row, (tuple, list)):
            return row[index] if index < len(row) else None
        return getattr(row, self.name, None)

    def text(self, value: Any) -> str:
        if value is None:
            return ""
        if isinstance(self.format, str):
            try:
                return FORMATS[self.format](value)
            except TypeError, ValueError:
                return str(value)
        return str(self.format(value) if self.format else value)

    def cell(self, value: Any) -> str | dict[str, Any]:
        """What goes to the JS: the text, or `{"t": text, "tone": tone}` in a column with a badge."""
        text = self.text(value)
        if self.badge is None or not text:
            return text
        tone = self.badge(value) if callable(self.badge) else self.badge.get(value, "outline")
        return {"t": text, "tone": tone}


# ---------------------------------------------------------------- tabela virtual


def _sort_prop(value: Any, sortable: set[str]) -> tuple[str, bool] | None:
    if isinstance(value, (list, tuple)) and len(value) == 2:
        col, desc = value
        if isinstance(col, str) and col in sortable and isinstance(desc, bool):
            return (col, desc)
    return None


def _clean_sort(data: Any, sortable: set[str]) -> Args:
    if not isinstance(data, (list, tuple)) or len(data) != 2:
        raise ValueError("invalid sort")
    col, desc = data
    if not isinstance(col, str) or col not in sortable or not isinstance(desc, bool):
        raise ValueError("invalid sort column")
    return Args((col, desc))


MAX_FILTER = 200  # characters of a column filter


def _clean_column(data: Any, names: set[str]) -> str:
    if not isinstance(data, str) or data not in names:
        raise ValueError("invalid column")
    return data


def _clean_pair(data: Any, names: set[str]) -> tuple[str, Any]:
    if not isinstance(data, (list, tuple)) or len(data) != 2:
        raise ValueError("invalid column")
    return _clean_column(data[0], names), data[1]


def _clean_reorder(data: Any, names: set[str]) -> Args:
    name, target = _clean_pair(data, names)
    return Args((name, _clean_column(target, names)))


def _clean_filter(data: Any, names: set[str]) -> Args:
    name, text = _clean_pair(data, names)
    if not isinstance(text, str):
        raise ValueError("invalid filter")
    return Args((name, text[:MAX_FILTER]))


def _clean_picks(data: Any, facets: Mapping[str, Sequence[tuple[str, int]]]) -> Args:
    """Values ticked in a column menu: only those the column offers pass."""
    name, values = _clean_pair(data, set(facets))
    known = {text for text, _ in facets[name]}
    if not isinstance(values, (list, tuple)) or not all(value in known for value in values):
        raise ValueError("invalid filter option")
    return Args((name, tuple(dict.fromkeys(values))))


def _clean_flag(data: Any) -> bool:
    if not isinstance(data, bool):
        raise ValueError("invalid selection")
    return data


_MENU_ICONS = {"search": "search", "filter": "list-filter", "hide": "eye-off", "grip": "grip-vertical"}


def _shown_columns(
    cols: tuple[TableColumn, ...], hidden: Iterable[str], order: Iterable[str]
) -> list[tuple[int, TableColumn]]:
    """The visible columns in display order, each with its position in `cols` (for tuple rows)."""
    hide = set(hidden)
    rank = {name: position for position, name in enumerate(order)}
    return sorted(  # sorted is stable: columns outside `order` keep the order they came in
        ((index, col) for index, col in enumerate(cols) if col.name not in hide),
        key=lambda pair: rank.get(pair[1].name, len(rank)),
    )


def _header_props(
    names: set[str],
    filters: Mapping[str, str] | None,
    facets: Mapping[str, Sequence[tuple[str, int]]],
    picks: Mapping[str, Sequence[str]] | None,
    *,
    can_hide: bool,
    can_reorder: bool,
) -> dict[str, Any]:
    """Props of the header: drag to reorder and, with `filters`, the column menu."""
    icons = None
    if filters is not None or can_reorder:
        icons = {name: icon_svg(icon) for name, icon in _MENU_ICONS.items()}
    props: dict[str, Any] = {"reorder": can_reorder or None, "menu_icons": icons}
    if filters is None:
        return props | {"filters": None, "hide": None, "facets": None, "picks": None}
    return props | {
        "filters": {k: v for k, v in filters.items() if k in names and v},
        "hide": can_hide or None,
        "facets": {k: [list(pair) for pair in v] for k, v in facets.items()},
        "picks": {k: list(v) for k, v in (picks or {}).items() if k in facets and v},
    }


class Table(Node):
    """Virtual table: 50 thousand rows without putting any of them in the tree.

    `Table(s.rows, columns=[TableColumn("name", "Name", sortable=True)], sort=Dash.sort, on_pick=Dash.pick)`.
    Clicking a sortable header emits `sort` with `[column, desc]` (the state sorts the rows); clicking a
    row or Enter emits `pick` with the index, swapped for the row itself before the handler. Keyboard: up/down
    arrows change the selection; Enter picks. Dragging the header edge changes the column width.

    - `checked=[ids]` binds the checkbox column (`ids` gives the id of each row; without it, the index);
      `on_check(state, id, checked)` and `on_check_all(state, checked)` handle the clicks.
    - `actions=[MenuItem("Edit", Dash.edit)]` puts a ⋯ menu on each row; the handler receives the row.
    - `hidden` hides columns by name; `order` gives their order (those not named come after);
      `fit=True` removes the height cap (paginated tables).
    - `on_reorder(state, column, target)`: press and drag a header over another.
    - `filters={column: text}` replaces click-to-sort with a header menu, with ascending and
      descending order, a search in the column (`on_filter(state, column, text)`) and hide (`on_hide(state, column)`).
      `facets={column: [(value, row count), ...]}` lists the column values in the menu, with checkboxes;
      `picks={column: [ticked values]}` and `on_picks(state, column, values)`. Filtering and sorting the rows is up
      to the state, as with `sort`.
    """

    kind = "table"

    def __init__(
        self,
        rows: Iterable[Any] = (),
        columns: Iterable[TableColumn] = (),
        *,
        sort: Any = None,
        on_sort: Handler | None = None,
        on_pick: Handler | None = None,
        selected: int | None = None,
        row_height: int = 40,
        empty: str | None = None,
        ids: Sequence[int] | None = None,
        checked: Iterable[int] | None = None,
        on_check: Handler | None = None,
        on_check_all: Handler | None = None,
        actions: Iterable[MenuEntry] = (),
        hidden: Iterable[str] = (),
        order: Iterable[str] = (),
        on_reorder: Handler | None = None,
        filters: Mapping[str, str] | None = None,
        on_filter: Handler | None = None,
        on_hide: Handler | None = None,
        facets: Mapping[str, Sequence[tuple[str, int]]] | None = None,
        picks: Mapping[str, Sequence[str]] | None = None,
        on_picks: Handler | None = None,
        fit: bool = False,
        **props: Any,
    ) -> None:
        cols = tuple(columns)
        data: Any = rows if isinstance(rows, (list, tuple)) else tuple(rows)
        if ids is not None and len(ids) != len(data):
            raise ValueError("`ids` must have one entry per row")
        version = current_builder().table_version(data)
        current_sort, setter = bind(sort, kind="Table")
        sortable = {col.name for col in cols if col.sortable}
        sort_prop = _sort_prop(current_sort, sortable)
        menu = tuple(actions)
        self.shown = _shown_columns(cols, hidden, order)
        names = {col.name for _, col in self.shown}
        shown_facets = {k: v for k, v in (facets or {}).items() if k in names}
        super().__init__(
            count=len(data),
            columns=[col.to_json() for _, col in self.shown],
            version=version,
            row_height=row_height,
            empty=pick(empty, "common.no_results"),
            selected=selected,
            sort=list(sort_prop) if sort_prop is not None else None,
            checked=None if checked is None else list(checked),
            actions=_menu_data(menu) if menu else None,
            actions_icon=icon_svg("ellipsis") if menu else None,
            fit=fit or None,
            **_header_props(
                names,
                filters,
                shown_facets,
                picks,
                can_hide=on_hide is not None,
                can_reorder=on_reorder is not None,
            ),
            **props,
        )
        # `clean=`, never a wrapper: the session finds the handler's own sub-state by looking at the function
        self.on("picks", on_picks, clean=lambda data: _clean_picks(data, shown_facets))
        self.on("reorder", on_reorder, clean=lambda data: _clean_reorder(data, names))
        self.on("filter", on_filter, clean=lambda data: _clean_filter(data, names))
        self.on("hide", on_hide, clean=lambda data: _clean_column(data, names))
        self.data = data
        self.ids = ids
        self.columns = cols
        self._bind_rows(on_pick, on_sort, setter, sortable, on_check, on_check_all, menu)

    def _bind_rows(
        self,
        on_pick: Handler | None,
        on_sort: Handler | None,
        setter: Handler | None,
        sortable: set[str],
        on_check: Handler | None,
        on_check_all: Handler | None,
        menu: tuple[MenuEntry, ...],
    ) -> None:
        self.on("pick", on_pick)
        if on_sort is not None:
            self.on("sort", on_sort, clean=lambda data: _clean_sort(data, sortable))
        else:
            self.on("sort", setter, clean=lambda data: tuple(_clean_sort(data, sortable)))
        self.on("check", on_check, clean=self._clean_check)
        self.on("check_all", on_check_all, clean=_clean_flag)
        for index, item in enumerate(menu):
            if isinstance(item, MenuItem) and not item.disabled:
                self.on(f"action:{_tag(item, index)}", item.on_click, clean=self._clean_row)

    def _known_id(self, row_id: Any) -> bool:
        if isinstance(row_id, bool) or not isinstance(row_id, int):
            return False
        return row_id in self.ids if self.ids is not None else 0 <= row_id < len(self.data)

    def _clean_check(self, data: Any) -> Args:
        if not isinstance(data, (list, tuple)) or len(data) != 2 or not self._known_id(data[0]):
            raise ValueError("invalid row selection")
        return Args((data[0], _clean_flag(data[1])))

    def _clean_row(self, row: Any) -> Any:
        if type(row) is not int or not 0 <= row < len(self.data):
            raise ValueError("invalid row action")
        return self.data[row]

    def slice_rows(self, start: int, end: int) -> dict[str, Any]:
        """Slice `[start, end)` as dicts per column (`_id` carries the id, if there is `ids`); the JS asks while
        scrolling."""
        count = len(self.data)
        first = max(0, min(int(start), count))
        last = max(first, min(int(end), count))
        rows = []
        for position in range(first, last):
            row = self.data[position]
            cells: dict[str, Any] = {col.name: col.cell(col.raw(row, index)) for index, col in self.shown}
            if self.ids is not None:
                cells["_id"] = self.ids[position]
            rows.append(cells)
        return {"rows": rows, "count": count}

    def transform_event(self, name: str, data: Any) -> Any:
        if name != "pick":
            return data
        if isinstance(data, bool) or not isinstance(data, int) or not 0 <= data < len(self.data):
            return None
        return self.data[data]


# ---------------------------------------------------------------- lista simples


class _ListItem(Node):
    kind = "listitem"

    def __init__(self, content: Node, index: int, disabled: bool = False) -> None:
        super().__init__(content, index=index, key=index, disabled=disabled or None)


class List(Node):
    """Simple (non-virtual) list with choice: `List(s.items, on_pick=..., selected=0)`.

    `render(item)` can return a component or text; without it, the item becomes text. Click or Enter emits
    `pick` with the index, swapped for the item before the handler. `disabled(item)` returns True for the item that
    cannot be chosen (arrows skip it). Arrows, Home/End, PageUp/PageDown and the first letter navigate.
    """

    kind = "list"

    def __init__(
        self,
        items: Iterable[Any] = (),
        render: Callable[[Any], Any] | None = None,
        *,
        on_pick: Handler | None = None,
        selected: int | None = None,
        disabled: Callable[[Any], bool] | None = None,
        empty: str | None = None,
        **props: Any,
    ) -> None:
        empty = pick(empty, "list.empty")
        empty = pick(empty, "list.empty")
        empty = pick(empty, "list.empty")
        data = tuple(items)
        off = frozenset(i for i, item in enumerate(data) if disabled is not None and disabled(item))
        children: list[Node] = []
        for index, item in enumerate(data):
            content = render(item) if render is not None else item
            children.append(_ListItem(coerce("" if content is None else content), index, index in off))
        if not children and empty:
            children.append(Text(empty, muted=True, key="empty"))
        super().__init__(*children, selected=selected, **props)
        self.data = data
        self.off = off
        self.on("pick", on_pick)

    def transform_event(self, name: str, data: Any) -> Any:
        if name != "pick":
            return data
        if isinstance(data, bool) or not isinstance(data, int) or not 0 <= data < len(self.data):
            return None
        if data in self.off:
            raise ValueError("item disabled")
        return self.data[data]


# ---------------------------------------------------------------- pagination and log


class Pagination(Node):
    """Numbered pages; `page` binds to state like the other controls (`Pagination(Dash.page, pages=10)`)."""

    kind = "pagination"

    def __init__(
        self,
        target: Any = 1,
        *,
        pages: int = 1,
        on_change: Handler | None = None,
        value: Any = UNSET,
        **props: Any,
    ) -> None:
        total = max(1, int(pages))
        current, setter = bind(target, kind="Pagination")
        shown = current if isinstance(current, int) and not isinstance(current, bool) else 1
        page = max(1, min(shown, total))

        def clean(data: Any) -> int:
            if isinstance(data, bool) or not isinstance(data, int):
                raise ValueError("page expected")
            return max(1, min(data, total))

        super().__init__(page=page, pages=total, **props)
        self.on("change", on_change or setter, value, clean=clean)


class Log(Node):
    """Monospace lines; with `follow=True` (default) it scrolls to the end on its own when new ones arrive.

    `on_scroll(state, event)` is the one from `Scroll`: receives a `ScrollEvent`.
    """

    kind = "log"

    def __init__(
        self, lines: str | Iterable[Any] = (), *, follow: bool = True, on_scroll: Handler | None = None, **props: Any
    ) -> None:
        text = lines.splitlines() if isinstance(lines, str) else [str(line) for line in lines]
        super().__init__(lines=text, follow=follow, **props)
        self.on("scroll", on_scroll, clean=_clean_scroll)
