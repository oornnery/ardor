"""`Tree` extras: the row menus (`menu`, `actions`) and moving a node (`on_move` with a `TreeMove`).

Both check the page's event against the items the `Tree` holds: an unknown node, an item that is not in that row's
menu, or a move into the node's own branch raise `ValueError`.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any

from ..overlay import MenuEntry, MenuItem, MenuLabel, MenuSeparator, _menu_data, _tag

if TYPE_CHECKING:
    from .tree import TreeItem, TreeMenu

type Handler = Callable[..., Any]
type Choices = dict[str, dict[int | str, MenuItem]]


@dataclass(frozen=True, slots=True)
class TreeMove:
    """What `Tree(on_move=...)` receives: node `id` goes under `parent` (`None` is the top level) at `index` among
    that parent's children, counted without the moved node. `index` is `None` for a drop into a lazy branch
    (`has_children=True`) whose children are not loaded: the page cannot count them, so it means "at the end"."""

    id: Any
    parent: Any
    index: int | None

    def apply(self, items: Iterable[TreeItem]) -> tuple[TreeItem, ...]:
        """`items` with the move done, as new `TreeItem`s: `self.nodes = move.apply(self.nodes)`."""
        moved: list[TreeItem] = []

        def take(level: Iterable[TreeItem]) -> tuple[TreeItem, ...]:
            kept = []
            for item in level:
                if item.id == self.id:
                    moved.append(item)
                else:
                    kept.append(replace(item, children=take(item.children)))
            return tuple(kept)

        def put(level: tuple[TreeItem, ...], here: bool) -> tuple[TreeItem, ...]:
            out = [replace(item, children=put(item.children, item.id == self.parent)) for item in level]
            if here:
                out.insert(len(out) if self.index is None else self.index, moved[0])
            return tuple(out)

        rest = take(items)
        if not moved:
            raise ValueError(f"TreeMove: no item {self.id!r}")
        return put(rest, self.parent is None)


def _entries(raw: Iterable[MenuEntry]) -> tuple[MenuEntry, ...]:
    entries = tuple(raw)
    for entry in entries:
        if not isinstance(entry, (MenuItem, MenuSeparator, MenuLabel)):
            raise TypeError(f"a Tree menu takes MenuItem, MenuSeparator and MenuLabel, got {type(entry).__name__}")
        if isinstance(entry, MenuItem) and (entry.on_click is not None or entry.to is not None):
            raise TypeError(f"Tree menu item {entry.text!r}: no on_click or to; on_menu/on_action get (id, key)")
    return entries


def _choices(entries: tuple[MenuEntry, ...]) -> dict[int | str, MenuItem]:
    return {_tag(e, n): e for n, e in enumerate(entries) if isinstance(e, MenuItem) and not e.disabled}


def row_menus(spec: TreeMenu, items: Iterable[TreeItem]) -> tuple[Any, dict[str, Any], Choices]:
    """`(data shared by every row or None, data per row, the items each row may choose)`."""
    keys = [(str(item.id), item) for item in items]
    if isinstance(spec, Sequence):
        entries = _entries(spec)
        if not entries:
            return None, {}, {}
        choices = _choices(entries)
        return _menu_data(entries), {}, {key: choices for key, _ in keys}
    rows: dict[str, Any] = {}
    picks: Choices = {}
    for key, item in keys:
        entries = _entries(spec(item))
        if entries:
            rows[key], picks[key] = _menu_data(entries), _choices(entries)
    return None, rows, picks


def attach(nodes: list[dict[str, Any]], field: str, rows: dict[str, Any]) -> None:
    """Put each row's menu data (`rows[key]`) in the node JSON the page draws from."""
    for node in nodes:
        if (data := rows.get(str(node["id"]))) is not None:
            node[field] = data
        attach(node["children"], field, rows)


def menu_handler(choices: Choices, by_key: dict[str, Any], fn: Handler | None, name: str) -> Handler | None:
    """`fn(state, id, key)`: the node's id and the chosen item's `key=` (or its index in the menu)."""
    if fn is None:
        if choices:
            raise ValueError(f"Tree: {name} needs a handler (on_{name.removesuffix('s')})")
        return None

    def handler(state: Any, data: Any) -> None:
        if not isinstance(data, (list, tuple)) or len(data) != 2:
            raise ValueError("invalid tree menu item")
        key, tag = data
        valid = isinstance(key, str) and isinstance(tag, (int, str)) and not isinstance(tag, bool)
        if not valid or tag not in choices.get(key, {}):
            raise ValueError("invalid tree menu item")
        fn(state, by_key[key], tag)

    return functools.wraps(fn)(handler)  # wraps: the handler's owner state


def _links(items: Iterable[TreeItem]) -> tuple[dict[str, str | None], dict[str | None, list[str]], set[str]]:
    """Each node's parent key, each parent's child keys (`None`: the top level), and the lazy branches not loaded."""
    parents: dict[str, str | None] = {}
    kids: dict[str | None, list[str]] = {None: []}
    unloaded: set[str] = set()

    def walk(level: Iterable[TreeItem], parent: str | None) -> None:
        for item in level:
            key = str(item.id)
            parents[key] = parent
            kids.setdefault(parent, []).append(key)
            if (item.has_children or item.loading) and not item.children:
                unloaded.add(key)
            walk(item.children, key)

    walk(items, None)
    return parents, kids, unloaded


def move_handler(items: Sequence[TreeItem], by_key: dict[str, Any], on_move: Handler | None) -> Handler | None:
    """Checks `[key, parent key or None, index or None]` and calls `on_move(state, TreeMove(...))`."""
    if on_move is None:
        return None
    parents, kids, unloaded = _links(items)

    def handler(state: Any, data: Any) -> None:
        if not isinstance(data, (list, tuple)) or len(data) != 3:
            raise ValueError("invalid tree move")
        key, parent, index = data
        if not isinstance(key, str) or key not in by_key or (index is not None and type(index) is not int):
            raise ValueError("invalid tree move")
        if parent is not None and (not isinstance(parent, str) or parent not in by_key):
            raise ValueError("invalid tree move")
        up = parent
        while up is not None:  # from the new parent to the top: meeting the node is a drop into its own branch
            if up == key:
                raise ValueError("a tree node cannot move into itself or its descendants")
            up = parents[up]
        if index is None and parent not in unloaded:
            raise ValueError("a tree move index is None only into a lazy branch not loaded yet")
        if index is not None and not 0 <= index <= len([k for k in kids.get(parent, []) if k != key]):
            raise ValueError("tree move index out of range")
        on_move(state, TreeMove(by_key[key], None if parent is None else by_key[parent], index))

    return functools.wraps(on_move)(handler)
