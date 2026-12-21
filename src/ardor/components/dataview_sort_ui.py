"""The "Sort" popover of a `DataView`: one row per sort key (field, direction, move up, move down, remove) and a
button to add one. Every control sends the whole new `DataQuery`."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..l10n import t
from ..tree import Node
from .dataview_fields import DataField
from .dataview_query import DataQuery
from .dataview_sort import ASC, DESC, MAX_SORTS, SortKey
from .form import Button
from .layout import Column, Row
from .overlay import Popover
from .pickers import Select

type Handler = Callable[..., Any]


def sortable(by_name: dict[str, DataField]) -> list[str]:
    """The fields a query may sort by (a relation that holds several rows has no order)."""
    return [n for n, f in by_name.items() if f.type != "relation" or not f.many]


def _row(q: DataQuery, at: int, names: list[str], by_name: dict[str, DataField], write: Handler) -> Node:
    keys = list(q.sort)
    name, direction = keys[at]
    used = {n for n, _ in keys}
    key = f"dv-sort-{at}"

    def put(new: list[SortKey]) -> DataQuery:
        return q.replace(sort=tuple(new))

    def swap(to: int) -> DataQuery:
        moved = keys.copy()
        moved[at], moved[to] = moved[to], moved[at]
        return put(moved)

    def pick(raw: Any) -> DataQuery:
        if not isinstance(raw, str) or raw not in names:
            raise ValueError("unknown field")
        return put([*keys[:at], (raw, direction), *keys[at + 1 :]])

    options = [(n, by_name[n].title) for n in names if n == name or n not in used]
    which = Select(name, options, width="10rem", key=f"{key}-field").on("change", write, clean=pick)
    flip = Button(
        "",
        icon="arrow-up" if direction == ASC else "arrow-down",
        variant="outline",
        tooltip=t("dataview.ascending") if direction == ASC else t("dataview.descending"),
        key=f"{key}-dir",
    )
    flip.on("click", write, value=put([*keys[:at], (name, DESC if direction == ASC else ASC), *keys[at + 1 :]]))
    up = Button(
        "", icon="chevron-up", variant="ghost", disabled=at == 0 or None, tooltip=t("dataview.move_up"), key=f"{key}-up"
    )
    down = Button(
        "",
        icon="chevron-down",
        variant="ghost",
        disabled=at == len(keys) - 1 or None,
        tooltip=t("dataview.move_down"),
        key=f"{key}-down",
    )
    drop = Button("", icon="x", variant="ghost", tooltip=t("dataview.remove_sort"), key=f"{key}-remove")
    if at > 0:
        up.on("click", write, value=swap(at - 1))
    if at < len(keys) - 1:
        down.on("click", write, value=swap(at + 1))
    drop.on("click", write, value=put([*keys[:at], *keys[at + 1 :]]))
    return Row(which, flip, up, down, drop, gap=1, align="center", key=key)


def sort_popover(q: DataQuery, by_name: dict[str, DataField], write: Handler) -> Node:
    names = sortable(by_name)
    rows = [_row(q, i, names, by_name, write) for i in range(len(q.sort))]
    free = next((n for n in names if n not in {k for k, _ in q.sort}), None)
    add = Button(
        t("dataview.sort"),
        icon="plus",
        variant="ghost",
        size="sm",
        disabled=free is None or len(q.sort) >= MAX_SORTS or None,
        key="dv-sort-add",
    )
    if free is not None and len(q.sort) < MAX_SORTS:
        add.on("click", write, value=q.replace(sort=(*q.sort, (free, ASC))))
    clear = Button(t("common.clear"), variant="ghost", size="sm", disabled=not q.sort or None, key="dv-sort-clear")
    clear.on("click", write, value=q.replace(sort=()))
    count = len(q.sort)
    return Popover(
        Column(*rows, Row(add, clear, gap=1), gap=2),
        trigger_text=t("dataview.sort_count", count=count) if count else t("dataview.sort"),
        trigger_icon="arrow-up-down",
        variant="outline",
        size="sm",
        key="dv-sort",
    )
