"""Data: virtual table (slices from Python), list, pagination, log and tree.

The rows of a `Table` never go into the tree: they stay in `node.data`, and the JS asks only for the visible ones with
`UI.transport.rows(id, start, end)`. `slice_rows` returns `{"rows": [dict per column], "count": n}`.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from ..icons import icon_svg
from ..l10n import format_date, format_datetime, format_money, format_number, format_percent, pick
from ..tree import UNSET, Node, Text, bind, coerce, current_builder
from .content import Tone
from .layout import _clean_scroll
from .overlay import MenuEntry, MenuItem, _menu_data
from .tree import attach, menu_handler, move_handler, row_menus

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


def _validated(clean: Callable[[Any], Any], setter: Any) -> Handler | None:
    if setter is None:
        return None

    def handler(state: Any, data: Any) -> None:
        setter(state, clean(data))

    return handler


# ---------------------------------------------------------------- tabela virtual


def _sort_prop(value: Any, sortable: set[str]) -> tuple[str, bool] | None:
    if isinstance(value, (list, tuple)) and len(value) == 2:
        col, desc = value
        if isinstance(col, str) and col in sortable and isinstance(desc, bool):
            return (col, desc)
    return None


def _sort_handler(on_sort: Handler | None, setter: Any, sortable: set[str]) -> Handler:
    def handler(state: Any, data: Any) -> None:
        if not isinstance(data, (list, tuple)) or len(data) != 2:
            raise ValueError("invalid sort")
        col, desc = data
        if not isinstance(col, str) or col not in sortable or not isinstance(desc, bool):
            raise ValueError("invalid sort column")
        if on_sort is not None:
            on_sort(state, col, desc)
        else:
            setter(state, (col, desc))

    return handler


MAX_FILTER = 200  # characters of a column filter


def _column_handler(fn: Handler, names: set[str], shape: str) -> Handler:
    """Validate what the header sends: `pair` = two columns, `text` = column and text, `name` = just the column."""

    def handler(state: Any, data: Any) -> None:
        if shape == "name":
            if data not in names:
                raise ValueError("invalid column")
            fn(state, data)
            return
        if not isinstance(data, (list, tuple)) or len(data) != 2 or data[0] not in names:
            raise ValueError("invalid column")
        if shape == "pair" and data[1] not in names:
            raise ValueError("invalid column")
        if shape == "text" and not isinstance(data[1], str):
            raise ValueError("invalid filter")
        fn(state, data[0], data[1][:MAX_FILTER] if shape == "text" else data[1])

    return handler


def _picks_handler(fn: Handler, facets: Mapping[str, Sequence[tuple[str, int]]]) -> Handler:
    """Values ticked in a column menu: only those the column offers pass."""

    def handler(state: Any, data: Any) -> None:
        if not isinstance(data, (list, tuple)) or len(data) != 2 or data[0] not in facets:
            raise ValueError("invalid column")
        known = {text for text, _ in facets[data[0]]}
        if not isinstance(data[1], (list, tuple)) or not all(value in known for value in data[1]):
            raise ValueError("invalid filter option")
        fn(state, data[0], tuple(dict.fromkeys(data[1])))

    return handler


def _check_handler(valid: Callable[[Any], bool], on_check: Handler) -> Handler:
    def handler(state: Any, data: Any) -> None:
        if not isinstance(data, (list, tuple)) or len(data) != 2 or not isinstance(data[1], bool) or not valid(data[0]):
            raise ValueError("invalid row selection")
        on_check(state, data[0], data[1])

    return handler


def _bool_handler(fn: Handler) -> Handler:
    def handler(state: Any, data: Any) -> None:
        if not isinstance(data, bool):
            raise ValueError("invalid selection")
        fn(state, data)

    return handler


_MENU_ICONS = {"search": "search", "filter": "list-filter", "hide": "eye-off", "grip": "grip-vertical"}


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
        hide = set(hidden)
        menu = tuple(actions)
        rank = {name: position for position, name in enumerate(order)}
        self.shown = sorted(  # sorted is stable: columns outside `order` keep the order they came in
            ((index, col) for index, col in enumerate(cols) if col.name not in hide),
            key=lambda pair: rank.get(pair[1].name, len(rank)),
        )
        names = {col.name for _, col in self.shown}
        menu_mode = filters is not None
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
            reorder=on_reorder is not None or None,
            filters={k: v for k, v in filters.items() if k in names and v} if filters is not None else None,
            hide=(menu_mode and on_hide is not None) or None,
            menu_icons={name: icon_svg(icon) for name, icon in _MENU_ICONS.items()}
            if menu_mode or on_reorder is not None
            else None,
            facets={k: [list(pair) for pair in v] for k, v in shown_facets.items()} if menu_mode else None,
            picks={k: list(v) for k, v in (picks or {}).items() if k in shown_facets and v} if menu_mode else None,
            **props,
        )
        if on_picks is not None:
            self.on("picks", _picks_handler(on_picks, shown_facets))
        if on_reorder is not None:
            self.on("reorder", _column_handler(on_reorder, names, "pair"))
        if on_filter is not None:
            self.on("filter", _column_handler(on_filter, names, "text"))
        if on_hide is not None:
            self.on("hide", _column_handler(on_hide, names, "name"))
        self.data = data
        self.ids = ids
        self.columns = cols
        self.on("pick", on_pick)
        if on_sort is not None or setter is not None:
            self.on("sort", _sort_handler(on_sort, setter, sortable))
        if on_check is not None:
            self.on("check", _check_handler(self._known_id, on_check))
        if on_check_all is not None:
            self.on("check_all", _bool_handler(on_check_all))
        calls = {index: item.on_click for index, item in enumerate(menu) if isinstance(item, MenuItem)}
        if any(calls.values()):
            self.on("action", self._action_handler(calls))

    def _known_id(self, row_id: Any) -> bool:
        if isinstance(row_id, bool) or not isinstance(row_id, int):
            return False
        return row_id in self.ids if self.ids is not None else 0 <= row_id < len(self.data)

    def _action_handler(self, calls: dict[int, Handler | None]) -> Handler:
        def handler(state: Any, data: Any) -> None:
            if not isinstance(data, (list, tuple)) or len(data) != 2 or not all(type(n) is int for n in data):
                raise ValueError("invalid row action")
            row, item = data
            if not 0 <= row < len(self.data) or calls.get(item) is None:
                raise ValueError("invalid row action")
            calls[item](state, self.data[row])  # ty: ignore[not-callable]

        return handler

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


# ---------------------------------------------------------------- pagination, log and tree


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
        self.on("change", on_change or _validated(clean, setter), value)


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


@dataclass(frozen=True, slots=True)
class TreeItem:
    """`Tree` node: `TreeItem("db", "Database", [TreeItem("tables", "Tables")])`.

    `icon` is a Lucide name. `has_children=True` shows the expander before the children are loaded: opening it
    sends the usual toggle event, the app loads, then passes the children. `loading=True` shows a spinner row
    under the open item meanwhile.
    """

    id: str
    label: str
    children: tuple[TreeItem, ...] = ()
    icon: str | None = None
    has_children: bool = False
    loading: bool = False

    def __init__(
        self,
        id: str,
        label: str,
        children: Iterable[TreeItem] = (),
        *,
        icon: str | None = None,
        has_children: bool = False,
        loading: bool = False,
    ) -> None:
        object.__setattr__(self, "id", id)
        object.__setattr__(self, "label", label)
        object.__setattr__(self, "children", tuple(children))
        object.__setattr__(self, "icon", icon)
        object.__setattr__(self, "has_children", has_children)
        object.__setattr__(self, "loading", loading)

    def to_json(self) -> dict[str, Any]:
        out: dict[str, Any] = {"id": self.id, "label": self.label, "children": [c.to_json() for c in self.children]}
        if self.icon:
            out["icon"] = icon_svg(self.icon)
        if self.has_children or self.loading:
            out["lazy"] = True
        if self.loading:
            out["loading"] = True
        return out


type TreeMenu = Sequence[MenuEntry] | Callable[[TreeItem], Sequence[MenuEntry]]


def _walk_items(items: Iterable[TreeItem]) -> Iterator[TreeItem]:
    for item in items:
        yield item
        yield from _walk_items(item.children)


def _tree_pick_handler(by_key: dict[str, Any], on_pick: Handler | None, setter: Any) -> Handler | None:
    if on_pick is None and setter is None:
        return None

    def handler(state: Any, data: Any) -> None:
        if not isinstance(data, str) or data not in by_key:
            raise ValueError("invalid tree node")
        item_id = by_key[data]
        if on_pick is not None:
            on_pick(state, item_id)
        else:
            setter(state, item_id)

    return functools.wraps(on_pick)(handler) if on_pick is not None else handler  # wraps: the handler's owner state


def _tree_toggle_handler(
    by_key: dict[str, Any], on_toggle: Handler | None, setter: Any, current: list[Any]
) -> Handler | None:
    if on_toggle is None and setter is None:
        return None

    def handler(state: Any, data: Any) -> None:
        if not isinstance(data, (list, tuple)) or len(data) != 2:
            raise ValueError("invalid expansion")
        key, open_ = data
        if not isinstance(key, str) or key not in by_key or not isinstance(open_, bool):
            raise ValueError("invalid expansion")
        item_id = by_key[key]
        if on_toggle is not None:
            on_toggle(state, item_id, open_)
            return
        ids = list(current)
        if open_ and not any(str(value) == key for value in ids):
            ids.append(item_id)
        elif not open_:
            ids = [value for value in ids if str(value) != key]
        setter(state, tuple(ids))

    return functools.wraps(on_toggle)(handler) if on_toggle is not None else handler


class Tree(Node):
    """ARIA tree (arrows, Home/End, Enter). `expanded` and `selected` bind to state like the other controls.

    `Tree(items, expanded=Dash.expanded, selected=Dash.selected)`: `pick` (node id) and
    `toggle` (`[id, open]`) events. Without binding, the JS still opens/closes and selects locally.

    - `menu=[MenuItem("Rename", key="rename"), ...]` opens on right click, Shift+F10 or the Menu key;
      `on_menu(state, id, key)` gets the node id and the item's `key=` (or its index). `actions=` puts the same kind
      of menu behind a ⋯ button at the row's end, shown on hover and focus (Tab from the row reaches it), and calls
      `on_action(state, id, key)`. Either can be a function of the `TreeItem` for a menu per row (`[]`: none).
    - `on_move(state, move)` turns on dragging rows: onto a row makes it a child, between rows reorders; a closed
      branch opens after a short hover. Alt+Up/Down reorder, Alt+Left moves out a level, Alt+Right into the node
      above. `move` is a `TreeMove(id, parent, index)`; the app moves the item and passes the new items.
    - `variant="flush"` drops the card (border, radius, height cap) and draws rows like `NavItem`, for a `Sidebar`;
      `max_height` caps the height (CSS length or px; the card's default is 20rem).
    """

    kind = "tree"

    def __init__(
        self,
        nodes: Iterable[TreeItem] = (),
        *,
        expanded: Any = (),
        selected: Any = None,
        on_pick: Handler | None = None,
        on_toggle: Handler | None = None,
        menu: TreeMenu = (),
        on_menu: Handler | None = None,
        actions: TreeMenu = (),
        on_action: Handler | None = None,
        on_move: Handler | None = None,
        variant: Literal["card", "flush"] = "card",
        max_height: int | str | None = None,
        **props: Any,
    ) -> None:
        if variant not in ("card", "flush"):
            raise ValueError(f"Tree: variant must be 'card' or 'flush', got {variant!r}")
        items = tuple(nodes)
        every = tuple(_walk_items(items))
        by_key = {str(item.id): item.id for item in every}
        current_expanded, expanded_setter = bind(expanded, kind="Tree")
        current_selected, selected_setter = bind(selected, kind="Tree")
        opened = list(current_expanded) if isinstance(current_expanded, (list, tuple, set)) else []
        chosen = current_selected if str(current_selected) in by_key else None
        menu_data, menu_rows, menu_choices = row_menus(menu, every)
        act_data, act_rows, act_choices = row_menus(actions, every)
        data = [item.to_json() for item in items]
        attach(data, "menu", menu_rows)
        attach(data, "actions", act_rows)
        super().__init__(
            nodes=data,
            expanded=opened,
            selected=chosen,
            menu=menu_data,
            actions=act_data,
            actions_icon=icon_svg("ellipsis") if act_data or act_rows else None,
            movable=on_move is not None or None,
            variant=variant if variant != "card" else None,
            max_height=max_height,
            **props,
        )
        self.on("pick", _tree_pick_handler(by_key, on_pick, selected_setter))
        self.on("toggle", _tree_toggle_handler(by_key, on_toggle, expanded_setter, opened))
        self.on("menu", menu_handler(menu_choices, by_key, on_menu, "menu"))
        self.on("action", menu_handler(act_choices, by_key, on_action, "actions"))
        self.on("move", move_handler(items, by_key, on_move))
