"""The columns of a `DataView`: `DataField` (type, validation, text shown, relations, rollup and formula settings)."""

from __future__ import annotations

import dataclasses
import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Literal

from ...l10n import format_date, format_number, t
from ..data import FORMATS
from ..grid import GridColumn, GridType, _field
from .formula import Err, is_number

type FieldType = Literal[
    "text", "number", "money", "date", "checkbox", "select", "multiselect", "relation", "rollup", "formula"
]

_GRID_KINDS: dict[str, GridType] = {
    "text": "text",
    "number": "number",
    "money": "number",
    "date": "date",
    "checkbox": "checkbox",
    "select": "select",
    "multiselect": "multi",
    "rollup": "text",
    "formula": "text",
}
FIELD_TYPES = ("text", "number", "money", "date", "checkbox", "select", "multiselect", "relation", "rollup", "formula")
COMPUTED = ("rollup", "formula")
DATE_ROLLUPS = ("earliest", "latest")  # `min` and `max` of dates
ROLLUPS = ("count", "sum", "avg", "min", "max", "list", *DATE_ROLLUPS)
RESULT_FORMATS = ("number", "money", "percent")  # the `TableColumn(format=...)` names that fit a computed number
MAX_TEXT = 10_000  # characters of a text value


@dataclass(frozen=True, slots=True, eq=False)
class DataField:
    """A column of `DataView`: `name` is the row field (a Python name, so a formula can use it); `label` is its title.

    `type` is one of `text`, `number`, `money`, `date` (`datetime.date`), `checkbox`, `select` and `multiselect`
    (from `options`), `relation`, `rollup` and `formula`. `editable=False` makes a stored field read-only; `hidden=True`
    keeps it out of the table, the cards and the filters (a cover image address, say); `width` is in px (table).

    `relation`: `to` are the rows it points at, `to_key` their key field and `to_label` the field shown. The row
    stores one key (`many=False`) or a tuple of keys (`many=True`); the labels must be unique.

    `required=True` marks the field a form view must have a value for (a checkbox is never missing).

    `rollup` (read-only) sums up other rows with `fn`: `count`, `sum`, `avg`, `min`, `max`, `list`,
    `earliest` or `latest` (`min` and `max` also take dates), over `field` of
    the rows a relation field of this row points at (`relation="orders"`), or of the rows that point at this one
    (`reverse=(tasks, "project")`: the rows of `tasks` whose `project` holds this row's key).

    A rollup `field` that is a formula (or a rollup) of the related table needs `to_fields`: that table's `DataField`s
    (or a function that returns them, which lets two tables read each other). The related rows are computed first,
    then rolled up; tables that read each other in a circle show `#CYCLE`.

    `formula` (read-only): a function `(row) -> value` that gets the row's values (stored, rollups and the formulas
    before it), or a text like `"price * qty"` (it may use dates, `days(due, today())`, and lists, `join(tags)`): see
    `formula_error` for what it may hold. A cell that cannot be
    computed shows `#ERR` (`#CYCLE` when formulas use each other in a circle).

    Numbers go right in the table, and `money` fields show as `$1,234.50` (the app's currency and separators) in every
    view. A number a rollup or formula computes goes right too; `format` (`"number"`, `"money"` or `"percent"`, rollup
    and formula only) says how to show it. A rollup `sum`, `avg`, `min` or `max` over `field` is `money` by itself
    when this view has a money field of that name; an `avg` shows two decimals at most.
    """

    name: str
    label: str | None = None
    type: FieldType = "text"
    options: tuple[str, ...] = ()
    editable: bool = True
    hidden: bool = False
    required: bool = False
    width: int | None = None
    to: Sequence[Any] = ()
    to_key: str = "id"
    to_label: str = "name"
    many: bool = False
    relation: str = ""
    reverse: tuple[Sequence[Any], str] | None = None
    field: str = ""
    fn: str = "count"
    formula: str | Callable[[Any], Any] | None = None
    format: Literal["number", "money", "percent"] | None = None
    to_fields: Sequence[DataField] | Callable[[], Sequence[DataField]] = ()
    _index: dict[Any, Any] = dataclasses.field(default_factory=dict, init=False, repr=False)

    def __post_init__(self) -> None:
        if not self.name.isidentifier():
            raise ValueError(f"field name {self.name!r} must be a Python name")
        if self.type not in FIELD_TYPES:
            raise ValueError(f"unknown type {self.type!r}; use {', '.join(FIELD_TYPES)}")
        object.__setattr__(self, "options", tuple(self.options))
        if self.type in ("select", "multiselect"):
            self._check_options()
        if self.type == "relation":
            self._set_relation()
        if self.type == "rollup":
            self._check_rollup()
        self._check_computed()

    def _check_options(self) -> None:
        texts = all(isinstance(o, str) and o for o in self.options)
        if not self.options or not texts or len(set(self.options)) != len(self.options):
            raise ValueError(f"field {self.name!r} needs unique non-empty text options")

    def _check_rollup(self) -> None:
        if bool(self.relation) == bool(self.reverse) or self.fn not in ROLLUPS:
            raise ValueError(f"rollup {self.name!r}: use one of relation= or reverse=, and fn in {ROLLUPS}")
        if self.fn != "count" and not self.field:
            raise ValueError(f"rollup {self.name!r} needs field=")

    def _check_computed(self) -> None:
        """The settings only rollups and formulas take; a computed field is read-only."""
        valid = isinstance(self.formula, str) or callable(self.formula)
        if (self.type == "formula") != (self.formula is not None) or (self.formula is not None and not valid):
            raise ValueError(f"field {self.name!r}: a formula field needs formula= (a text or a function), others none")
        if self.format is not None and (self.type not in COMPUTED or self.format not in RESULT_FORMATS):
            raise ValueError(f"field {self.name!r}: format ({', '.join(RESULT_FORMATS)}) is for rollups and formulas")
        if self.to_fields and self.type != "rollup":
            raise ValueError(f"field {self.name!r}: to_fields is for rollups")
        if not callable(self.to_fields):
            object.__setattr__(self, "to_fields", tuple(self.to_fields))
        if self.type in COMPUTED:
            object.__setattr__(self, "editable", False)

    def _set_relation(self) -> None:
        rows = tuple(self.to)
        object.__setattr__(self, "to", rows)
        index = {row_key(r, self.to_key): r for r in rows}
        labels = [self._label_of(r, k) for k, r in index.items()]
        if len(index) != len(rows) or "" in index:
            raise ValueError(f"relation {self.name!r}: the keys of `to` must be unique and not empty")
        if len(set(labels)) != len(labels):
            raise ValueError(f"relation {self.name!r}: the labels of `to` must be unique")
        self._index.update(index)

    def _label_of(self, row: Any, key: Any) -> str:
        return str(_field(row, self.to_label) or key)

    @property
    def title(self) -> str:
        return self.label or self.name.replace("_", " ").capitalize()

    @property
    def computed(self) -> bool:
        return self.type in COMPUTED

    def choices(self) -> tuple[tuple[Any, str], ...]:
        """The `(value, label)` a select or relation field can hold; empty for other types."""
        if self.type == "relation":
            return tuple((k, self._label_of(r, k)) for k, r in self._index.items())
        return tuple((o, o) for o in self.options)

    def show(self, value: Any) -> str:
        """The text of a value: what cards, rows and search use."""
        if value is None:
            return ""
        match self.type:
            case "date":
                return value.isoformat() if isinstance(value, date) else str(value)
            case "checkbox":
                return t("common.yes") if value else t("common.no")
            case "multiselect":
                return ", ".join(map(str, value))
            case "relation":
                labels = dict(self.choices())
                return ", ".join(labels.get(k, str(k)) for k in keys_of(value))
            case _ if isinstance(value, date):
                return format_date(value)  # a date a rollup or a formula computed, in the locale's order
            case _ if not is_number(value):
                return str(value)
            case _ if (fmt := "money" if self.type == "money" else self.format) is not None:
                return FORMATS[fmt](value)
            case _:
                return _number_text(value)

    # ------------------------------------------------------------ what the page sends

    def clean(self, raw: Any) -> Any:
        """Validate a new value for this field and return what the row should store; `ValueError` if it does not fit."""
        if not self.editable:
            raise ValueError(f"field {self.name!r} is read-only")
        return getattr(self, f"_clean_{self.type}")(raw)

    def _clean_text(self, raw: Any) -> str:
        if raw is None:
            return ""
        if not isinstance(raw, str) or len(raw) > MAX_TEXT:
            raise ValueError("invalid text")
        return raw

    def _clean_number(self, raw: Any) -> int | float | None:
        if raw is None:
            return None
        if not is_number(raw) or not math.isfinite(raw):
            raise ValueError("invalid number")
        return raw

    _clean_money = _clean_number

    def _clean_date(self, raw: Any) -> date | None:
        if raw is None:
            return None
        if not isinstance(raw, date):
            raise ValueError("invalid date")
        return raw.date() if isinstance(raw, datetime) else raw

    def _clean_checkbox(self, raw: Any) -> bool:
        if not isinstance(raw, bool):
            raise ValueError("invalid checkbox value")
        return raw

    def _clean_select(self, raw: Any) -> str | None:
        if raw in (None, ""):
            return None
        if raw not in self.options:
            raise ValueError(f"{raw!r} is not an option of {self.name!r}")
        return raw

    def _clean_multiselect(self, raw: Any) -> tuple[str, ...]:
        items = keys_of(raw)
        if not all(o in self.options for o in items) or len(set(items)) != len(items):
            raise ValueError(f"invalid options for {self.name!r}")
        return items

    def _clean_relation(self, raw: Any) -> Any:
        if not self.many and isinstance(raw, (list, tuple)):
            raise ValueError(f"relation {self.name!r} holds one row")
        keys = keys_of(raw)
        known = all(isinstance(k, (str, int)) and not isinstance(k, bool) and k in self._index for k in keys)
        if not known or len(set(keys)) != len(keys):
            raise ValueError(f"unknown row for relation {self.name!r}")
        if self.many:
            return keys
        return keys[0] if keys else None

    # ------------------------------------------------------------ the table view (DataGrid)

    def numeric(self, values: Iterable[Any] = ()) -> bool:
        """Whether a computed column holds numbers (`values` are its cells): a rollup that is not a list, a formula
        with a `format` or whose cells that are not errors or empty are all numbers."""
        if self.type == "rollup":
            return self.fn not in ("list", *DATE_ROLLUPS) and not any(isinstance(v, date) for v in values)
        if self.type != "formula":
            return False
        cells = [v for v in values if v not in (None, "") and not isinstance(v, Err)]
        return self.format is not None or (bool(cells) and all(is_number(v) for v in cells))

    def grid_column(self, values: Iterable[Any] = ()) -> GridColumn:
        kind: GridType = ("multi" if self.many else "select") if self.type == "relation" else _GRID_KINDS[self.type]
        options = tuple(label for _, label in self.choices())
        return GridColumn(
            self.name,
            self.title,
            kind,
            options,
            width=self.width,
            editable=self.editable,
            format="money" if self.type == "money" else None,
            align="right" if self.numeric(values) else None,
        )

    def grid_value(self, value: Any) -> Any:
        """The value as the grid holds it (a relation by its labels, a computed cell as text)."""
        if self.computed:
            return self.show(value)
        if self.type == "relation":
            labels = tuple(dict(self.choices()).get(k, str(k)) for k in keys_of(value))
            return labels if self.many else (labels[0] if labels else None)
        return value.date() if isinstance(value, datetime) else value

    def from_grid(self, value: Any) -> Any:
        """The value the grid sent (a relation by its labels) as the keys the row stores."""
        if self.type != "relation":
            return value
        by_label = {label: key for key, label in self.choices()}
        labels = keys_of(value)
        if any(v not in by_label for v in labels):
            raise ValueError(f"unknown row for relation {self.name!r}")
        keys = tuple(by_label[v] for v in labels)
        return keys if self.many else (keys[0] if keys else None)


def keys_of(value: Any) -> tuple[Any, ...]:
    """The keys a relation value holds (it is a key, a tuple of keys or empty)."""
    if value is None or value == ():
        return ()
    return tuple(value) if isinstance(value, (tuple, list)) else (value,)


def _number_text(value: int | float) -> str:
    if isinstance(value, int):
        return str(value)
    return str(int(value)) if value.is_integer() else format_number(value)


def row_key(row: Any, name: str) -> str | int:
    """The key of a row: its `name` field, which must be a non-empty text or an integer."""
    value = _field(row, name)
    if isinstance(value, bool) or not isinstance(value, (str, int)) or value == "":
        raise ValueError(f"every row needs a text or integer `{name}`")
    return value


def check_fields(fields: Sequence[DataField]) -> dict[str, DataField]:
    """The fields by name; `ValueError` for repeated names or a rollup that points at no relation."""
    by_name = {f.name: f for f in fields}
    if not fields or len(by_name) != len(fields):
        raise ValueError("DataView needs fields with unique names")
    for f in fields:
        if f.type == "rollup" and f.relation and (by_name.get(f.relation) or f).type != "relation":
            raise ValueError(f"rollup {f.name!r}: {f.relation!r} is not a relation field")
        money = f.fn in ("sum", "avg", "min", "max") and (by_name.get(f.field) or f).type == "money"
        if f.type == "rollup" and f.format is None and money:
            by_name[f.name] = dataclasses.replace(f, format="money")
    return by_name
