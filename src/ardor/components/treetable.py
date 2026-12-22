"""TreeTable: table with tree rows (WAI-ARIA `treegrid` pattern).

With `expanded` bound to a field (or `on_expand`), only the visible rows (the roots and the children of open
rows) go to the page. Without that, all go and the page opens and closes them on its own.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from typing import Any

from ..tree import Node, bind
from .data import Handler, TableColumn
from .tree.tree import _tree_pick_handler, _tree_toggle_handler


@dataclass(frozen=True, slots=True)
class TreeRow:
    """`TreeTable` row: `TreeRow("src", {"name": "src", "size": 0}, [TreeRow(...)])`.

    `cells` is what `Table` accepts as a row (dict, tuple or object): each `TableColumn` reads its part.

    `has_children=True` shows the arrow before the children are loaded: opening the row sends the usual
    `on_expand`, the app loads, then passes the children. `loading=True` shows a spinner row under the open row
    meanwhile. Both need `expanded` bound or `on_expand`: the page cannot load anything by itself.
    """

    id: Any
    cells: Any = ()
    children: Sequence[TreeRow] = ()
    has_children: bool = False
    loading: bool = False

    @property
    def lazy(self) -> bool:
        return self.has_children or self.loading

    def __post_init__(self) -> None:
        object.__setattr__(self, "children", tuple(self.children))


def _walk(rows: Iterable[TreeRow]) -> Iterator[TreeRow]:
    for row in rows:
        yield row
        yield from _walk(row.children)


class TreeTable(Node):
    """Tree table: the first column carries the per-level indent and the open/close arrow.

    `TreeTable(rows, columns, expanded=Files.open, selected=Files.picked)`: `rows` are `TreeRow`; columns
    are `TableColumn` (format, alignment and `badge` as in `Table`). `expanded` (open ids) and `selected`
    (row id) bind to state and write on their own; `on_expand(state, id, open)` and `on_select(state, id)`
    replace them. Without `expanded` bound to a field or `on_expand`, the page opens and closes rows itself
    (like `Tree`) and `expanded` only says which start open.

    A row with `TreeRow(has_children=True)` loads its children on demand, like `Tree`: bind `expanded` or pass
    `on_expand`, load when the row opens and pass the children (`loading=True` shows a spinner row meanwhile).

    Keyboard: up/down move; right opens or goes to the first child; left closes or goes to the parent;
    Home/End; Enter or Space selects. Duplicate ids raise `ValueError`.
    """

    kind = "treetable"

    def __init__(
        self,
        rows: Iterable[TreeRow] = (),
        columns: Iterable[TableColumn] = (),
        *,
        expanded: Any = (),
        selected: Any = None,
        on_expand: Handler | None = None,
        on_select: Handler | None = None,
        **props: Any,
    ) -> None:
        roots = tuple(rows)
        cols = tuple(columns)
        by_key: dict[str, Any] = {}
        for row in _walk(roots):
            if str(row.id) in by_key:
                raise ValueError(f"duplicate row id: {row.id!r}")
            by_key[str(row.id)] = row.id
        current_expanded, expanded_setter = bind(expanded, kind="TreeTable")
        current_selected, selected_setter = bind(selected, kind="TreeTable")
        opened = list(current_expanded) if isinstance(current_expanded, (list, tuple, set, frozenset)) else []
        local = expanded_setter is None and on_expand is None
        shown = self._visible(roots, cols, {str(v) for v in opened}, everything=local)
        chosen = str(current_selected) if current_selected is not None and str(current_selected) in by_key else None
        super().__init__(columns=[col.to_json() for col in cols], rows=shown, selected=chosen, local=local, **props)
        self.on("pick", _tree_pick_handler(by_key, on_select, selected_setter))
        self.on("toggle", _tree_toggle_handler(by_key, on_expand, expanded_setter, opened))

    @staticmethod
    def _visible(
        roots: Sequence[TreeRow], cols: tuple[TableColumn, ...], opened: set[str], *, everything: bool = False
    ) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []

        def walk(items: Sequence[TreeRow], level: int, parent: str | None) -> None:
            for row in items:
                key = str(row.id)
                kids = bool(row.children) or row.lazy
                open_ = kids and key in opened
                item = {
                    "id": key,
                    "level": level,
                    "parent": parent,
                    "kids": kids,
                    "open": open_,
                    "cells": [col.cell(col.raw(row.cells, i)) for i, col in enumerate(cols)],
                }
                out.append({**item, "loading": True} if row.loading else item)
                if open_ or everything:
                    walk(row.children, level + 1, key)

        walk(roots, 1, None)
        return out
