"""`ViewSpec`: one way to show the rows of a `DataView`, with the columns and cards it shows."""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal

from .dataview_fields import DataField
from .grid import MAX_WIDTH

type ViewKind = Literal["table", "board", "list", "gallery", "calendar"]

VIEW_ICONS = {"table": "table", "board": "kanban", "list": "list", "gallery": "layout-grid", "calendar": "calendar"}


def groupable(field: DataField) -> bool:
    return field.type == "select" or (field.type == "relation" and not field.many)


@dataclass(frozen=True, slots=True)
class ViewSpec:
    """One way to show the rows of a `DataView`. `kind` is `table`, `board`, `list`, `gallery` or `calendar`.

    `group_by`: the select (or single relation) field that makes the board columns, and the list groups (a list may
    leave it empty). `cover`: the field with the image of a gallery card. `date`: the date field of the calendar.
    `fields`: the fields a card or a row shows besides the title (default: the first few). `label` names the tab.

    What the user changes in the view, for the app to keep: `hidden` are the fields left out (of the table, and of
    the cards of the other views), `widths` the width in px of table columns (a dict, or `(field, px)` pairs) and
    `order` the order of the table columns (fields it does not list follow, in their own order). `replace(...)`
    returns a copy with changes.
    """

    kind: ViewKind
    label: str | None = None
    group_by: str = ""
    cover: str = ""
    date: str = ""
    fields: tuple[str, ...] = ()
    hidden: tuple[str, ...] = ()
    widths: Any = ()
    order: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.kind not in VIEW_ICONS:
            raise ValueError(f"unknown view {self.kind!r}; use {', '.join(VIEW_ICONS)}")
        for name in ("fields", "hidden", "order"):
            object.__setattr__(self, name, tuple(getattr(self, name)))
        pairs = self.widths.items() if isinstance(self.widths, Mapping) else self.widths
        widths = tuple((str(name), width) for name, width in pairs)
        if not all(isinstance(w, int) and not isinstance(w, bool) and 0 < w <= MAX_WIDTH for _, w in widths):
            raise ValueError(f"a width is a whole number of px from 1 to {MAX_WIDTH}")
        object.__setattr__(self, "widths", widths)
        if len(set(self.order)) != len(self.order) or len(set(self.hidden)) != len(self.hidden):
            raise ValueError("hidden and order list each field once")

    @property
    def title(self) -> str:
        return self.label or self.kind.capitalize()

    @property
    def width_of(self) -> dict[str, int]:
        """`widths` as a dict, by field."""
        return dict(self.widths)

    def replace(self, **changes: Any) -> ViewSpec:
        return dataclasses.replace(self, **changes)

    def check(self, by_name: dict[str, DataField]) -> None:
        """`ValueError` if the view needs a field the data does not have or that does not fit."""
        for name in (self.group_by, self.cover, self.date, *self.fields, *self.hidden, *self.order, *self.width_of):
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
