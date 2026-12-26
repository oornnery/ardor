"""The "Filter" popover of a `DataView`: a small builder with a row per condition (field, condition, value) and
nested AND/OR groups. Every control sends the whole new `DataQuery`, built from the current one and checked
(`check_filters`) before the handler sees it, so a value or a condition the field cannot take never gets through."""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any, cast

from ...l10n import t
from ...tree import Node, Text
from ..form import Button, Input, ToggleGroup
from ..layout import Column, Row
from ..overlay import Popover
from ..pickers import Combobox, DatePicker, Select
from .conditions import CONDITIONS, LEGACY, default_op, label, shape
from .fields import DataField
from .filter_tree import edit_group, with_item, with_mode
from .query import MAX_FILTER_DEPTH, MAX_FILTERS, MODES, DataFilter, DataQuery, FilterGroup, Op, check_filters

type Handler = Callable[..., Any]

_MODE_OPTIONS = (("and", "And"), ("or", "Or"))
_BOX = {"border": "1px solid var(--border)", "border-radius": "var(--radius)"}
_WIDTH = "8.5rem"


@dataclass(frozen=True, slots=True)
class _Builder:
    q: DataQuery
    fields: dict[str, DataField]
    names: tuple[str, ...]  # the fields a new condition may pick: the ones that are not `hidden`
    kinds: dict[str, str]
    write: Handler

    def edit(self, path: tuple[int, ...], change: Callable[[FilterGroup], FilterGroup]) -> DataQuery:
        new = edit_group(self.q, path, change)
        check_filters(new, self.fields)
        return new

    def put(self, path: tuple[int, ...], at: int, flt: DataFilter | None) -> DataQuery:
        return self.edit(path, lambda g: with_item(g, at, flt))

    def fresh(self, name: str) -> DataFilter:
        op = default_op(self.kinds[name])
        return DataFilter(name, cast("Op", op), _blank(shape(op, self.kinds[name])))


# ---------------------------------------------------------------- values


def _text(raw: Any) -> str | None:
    if not isinstance(raw, str):
        raise ValueError("a text was expected")
    return raw or None


def _number(raw: Any) -> int | float | None:
    text = _text(raw)
    if text is None:
        return None
    return float(text) if any(c in text for c in ".eE") else int(text)


def _day(raw: Any) -> date | None:
    text = _text(raw)
    return None if text is None else date.fromisoformat(text)


def _span(raw: Any) -> tuple[date | None, date | None]:
    if not isinstance(raw, (list, tuple)) or len(raw) != 2:
        raise ValueError("a (start, end) range was expected")
    return _day(raw[0]), _day(raw[1])


def _pick(raw: Any) -> tuple[Any, ...]:
    if not isinstance(raw, (list, tuple)):
        raise ValueError("a list of options was expected")
    return tuple(raw)


def _key(raw: Any) -> Any:
    return None if raw == "" else raw


def _iso(value: date | None) -> str:
    return value.isoformat() if value else ""


def _blank(sh: str) -> Any:
    return (None, None) if sh in ("pair", "span") else () if sh == "picks" else None


# ---------------------------------------------------------------- one row


@dataclass(frozen=True, slots=True)
class _Cell:
    """The condition being edited: where it is, and the query a change of its value gives."""

    b: _Builder
    path: tuple[int, ...]
    at: int
    flt: DataFilter
    key: str

    def sets(self, parse: Callable[[Any], Any], end: int | None = None) -> Callable[[Any], DataQuery]:
        """The `clean` of a control: parse what the page sent and put it in the value (or in one `end` of a pair)."""

        def clean(raw: Any) -> DataQuery:
            value = parse(raw)
            if end is not None:
                pair = list(self.flt.value or (None, None))
                pair[end] = value
                value = tuple(pair)
            return self.b.put(self.path, self.at, dataclasses.replace(self.flt, value=value))

        return clean

    def box(
        self, shown: Any, parse: Callable[[Any], Any], hint: str, name: str, end: int | None = None, **props: Any
    ) -> Node:
        text = "" if shown is None else str(shown)
        node = Input(text, placeholder=hint, debounce=250, key=f"{self.key}-{name}", **props)
        return node.on("change", self.b.write, clean=self.sets(parse, end), echo="leave")


def _editors(cell: _Cell) -> list[Node]:
    """The control or controls for the value of a condition, each sending the new query."""
    flt, key, write = cell.flt, cell.key, cell.b.write
    sh = shape(flt.op, cell.b.kinds[flt.field])
    value = flt.value if flt.value is not None else _blank(sh)
    if sh == "none":
        return []
    if sh == "text":
        return [cell.box(value, _text, t("dataview.value"), "value", width=_WIDTH)]
    if sh in ("number", "count"):
        return [
            cell.box(
                value,
                _number,
                t("dataview.days") if sh == "count" else t("dataview.number"),
                "value",
                type="number",
                width=_WIDTH,
            )
        ]
    if sh == "pair":
        return [
            cell.box(value[0], _number, t("dataview.from"), "low", 0, type="number", width="4.4rem"),
            cell.box(value[1], _number, "To", "high", 1, type="number", width="4.4rem"),
        ]
    if sh == "day":
        return [
            DatePicker(_iso(value), key=f"{key}-value", width=_WIDTH).on(
                "change", write, clean=cell.sets(_day), echo=True
            )
        ]
    if sh == "span":
        picker = DatePicker((_iso(value[0]), _iso(value[1])), mode="range", key=f"{key}-value", width=_WIDTH)
        return [picker.on("change", write, clean=cell.sets(_span), echo=True)]
    choices = cell.b.fields[flt.field].choices()
    if sh == "picks":
        picks = Combobox(
            list(value), choices, multi=True, placeholder=t("dataview.choose"), key=f"{key}-value", width=_WIDTH
        )
        return [picks.on("change", write, clean=cell.sets(_pick), echo=True)]
    one = Select(
        "" if value is None else value, [("", t("dataview.choose")), *choices], key=f"{key}-value", width=_WIDTH
    )
    return [one.on("change", write, clean=cell.sets(_key), echo=True)]


def _row(b: _Builder, path: tuple[int, ...], at: int, flt: DataFilter) -> Node:
    key = f"dv-f-{'-'.join(map(str, (*path, at)))}"
    kind = b.kinds[flt.field]
    names = [(n, b.fields[n].title) for n in dict.fromkeys((*b.names, flt.field))]
    ops = (*CONDITIONS[kind], *((flt.op,) if flt.op in LEGACY.get(kind, ()) else ()))
    which = Select(flt.field, names, width=_WIDTH, key=f"{key}-field")
    cond = Select(flt.op, [(op, label(op, kind)) for op in ops], width=_WIDTH, key=f"{key}-op")
    drop = Button("", icon="x", variant="ghost", tooltip=t("dataview.remove_filter"), key=f"{key}-remove")
    which.on("change", b.write, clean=lambda raw: b.put(path, at, _moved(b, flt, _known(raw, b.names))), echo=True)
    cond.on(
        "change", b.write, clean=lambda raw: b.put(path, at, _recond(b, flt, _known(raw, ops, "condition"))), echo=True
    )
    drop.on("click", b.write, value=b.put(path, at, None))
    cell = _Cell(b, path, at, flt, key)
    return Row(which, cond, *_editors(cell), drop, gap=2, wrap=True, align="center", key=key)


def _known(raw: Any, allowed: Any, what: str = "field") -> str:
    if not isinstance(raw, str) or raw not in allowed:
        raise ValueError(f"unknown {what}")
    return raw


def _moved(b: _Builder, old: DataFilter, name: str) -> DataFilter:
    """The condition after the field changed: kept when the new field filters the same way, else a fresh one."""
    same = b.kinds[name] == b.kinds[old.field] and b.kinds[name] in ("text", "number", "date")
    return DataFilter(name, old.op, old.value) if same else b.fresh(name)


def _recond(b: _Builder, old: DataFilter, op: str) -> DataFilter:
    kind = b.kinds[old.field]
    keep = shape(op, kind) == shape(old.op, kind)
    return DataFilter(old.field, cast("Op", op), old.value if keep else _blank(shape(op, kind)))


# ---------------------------------------------------------------- groups


def _footer(b: _Builder, path: tuple[int, ...], key: str) -> Row:
    """The "Filter" and "Group" buttons: off when the query is full or the groups are as deep as they may be."""
    full = sum(1 for _ in b.q.leaves()) >= MAX_FILTERS or not b.names
    deep = len(path) >= MAX_FILTER_DEPTH - 1
    add = Button(t("dataview.filter"), icon="plus", variant="ghost", size="sm", disabled=full or None, key=f"{key}-add")
    nest = Button(
        t("dataview.group"), icon="plus", variant="ghost", size="sm", disabled=full or deep or None, key=f"{key}-nest"
    )
    if not full:
        first = b.fresh(b.names[0])
        add.on("click", b.write, value=b.edit(path, lambda g: with_item(g, None, first)))
        if not deep:
            nest.on("click", b.write, value=b.edit(path, lambda g: with_item(g, None, FilterGroup((first,)))))
    return Row(add, nest, gap=1)


def _group(b: _Builder, path: tuple[int, ...], group: FilterGroup, drop: Any = None) -> Node:
    key = f"dv-g-{'-'.join(map(str, path)) or 'root'}"
    mode = ToggleGroup(group.mode, _MODE_OPTIONS, required=True, key=f"{key}-mode")
    mode.on(
        "change", b.write, clean=lambda raw: b.edit(path, lambda g: with_mode(g, _known(raw, MODES, "mode"))), echo=True
    )
    head: list[Node] = [mode]
    if drop is not None:
        head.append(
            Button("", icon="x", variant="ghost", size="sm", tooltip=t("dataview.remove_group"), key=f"{key}-remove")
        )
        head[-1].on("click", b.write, value=drop)
    rows = [
        _group(b, (*path, i), item, b.put(path, i, None)) if isinstance(item, FilterGroup) else _row(b, path, i, item)
        for i, item in enumerate(group.items)
    ]
    if not rows:
        rows = [Text(t("dataview.no_filters"), muted=True, size="sm", key=f"{key}-none")]
    box: dict[str, Any] = {"pad": 2, "css": _BOX} if path else {}
    top = Row(*head, gap=2, align="center", justify="between")
    return Column(top, *rows, _footer(b, path, key), gap=2, key=key, **box)


def filter_popover(q: DataQuery, fields: dict[str, DataField], kinds: dict[str, str], write: Handler) -> Node:
    """The button and the panel of the builder. `kinds` is how each field is filtered (`effective_kind`)."""
    b = _Builder(q, fields, tuple(n for n, f in fields.items() if not f.hidden), kinds, write)
    clear = Button(
        t("dataview.clear_filters"), variant="ghost", size="sm", disabled=not q.filters or None, key="dv-clear"
    )
    clear.on("click", write, value=q.replace(filters=(), match="and"))
    count = sum(1 for _ in q.leaves())
    return Popover(
        Column(_group(b, (), q.root), clear, gap=3),
        trigger_text=t("dataview.filter_count", count=count) if count else t("dataview.filter"),
        trigger_icon="list-filter",
        variant="outline",
        size="sm",
        css={"--popover-max": "40rem"},
        key="dv-filter",
    )
