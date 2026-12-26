"""`Properties`: a typed key/value block for the top of a page (icon, label and an editor chosen by the type)."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal
from urllib.parse import urlsplit

from ..l10n import pick, t
from ..tree import Node, Text
from .content import Avatar, Badge, Icon, Link
from .dataview.fields import DataField, FieldType
from .form import Button, Checkbox, Input
from .layout import Column, Row
from .pickers import Combobox, DatePicker, Select

type Handler = Callable[..., Any]
type PropertyType = Literal["text", "number", "date", "checkbox", "select", "multiselect", "person", "url"]

__all__ = ["PROPERTY_TYPES", "Properties", "Property"]
PROPERTY_TYPES = ("text", "number", "date", "checkbox", "select", "multiselect", "person", "url")
_ICONS = {
    "text": "type",
    "number": "hash",
    "date": "calendar",
    "checkbox": "square-check",
    "select": "list",
    "multiselect": "tags",
    "person": "user",
    "url": "link",
}
URL_SCHEMES = ("http", "https", "mailto")
MAX_URL = 2048  # characters of a url value
MAX_PROPERTIES = 100


def _unknown_type(kind: object) -> ValueError:
    return ValueError(f"unknown property type {kind!r}; use {', '.join(PROPERTY_TYPES)}")


def _base_type(kind: PropertyType) -> FieldType:
    """The `DataField` type that holds the value."""
    if kind == "person":
        return "select"
    if kind == "url":
        return "text"
    return kind


@dataclass(frozen=True, slots=True)
class Property:
    """One property: `name` (a Python name, the key of `values`), `label`, `type` and, for `select`, `multiselect` and
    `person`, the `options` (the people are the options of `person`). `icon` is a Lucide name (the type has a default).

    The value is checked by `DataField` (the same types and rules as `DataView`); `person` is a `select` of names
    and `url` a text that must be an `http`, `https` or `mailto` address. `editable=False` makes one row read-only.
    """

    name: str
    label: str | None = None
    type: PropertyType = "text"
    options: tuple[str, ...] = ()
    icon: str | None = None
    editable: bool = True
    _field: DataField = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self.type not in PROPERTY_TYPES:
            raise _unknown_type(self.type)
        object.__setattr__(self, "options", tuple(self.options))
        object.__setattr__(self, "_field", DataField(self.name, self.label, _base_type(self.type), self.options))

    @classmethod
    def of(cls, item: Property | DataField) -> Property:
        """A `Property` from itself or from a `DataField` of a type properties have."""
        if isinstance(item, Property):
            return item
        if item.type not in PROPERTY_TYPES:
            raise _unknown_type(item.type)
        return cls(item.name, item.label, item.type, item.options, editable=item.editable)

    @property
    def title(self) -> str:
        return self._field.title

    @property
    def glyph(self) -> str:
        return self.icon or _ICONS[self.type]

    def show(self, value: Any) -> str:
        return self._field.show(self.coerce(value))

    def coerce(self, raw: Any) -> Any:
        """The value stored for `raw` (a page edit or a stored value); `ValueError` if it does not fit."""
        if self.type == "number" and isinstance(raw, str):
            raw = _number(raw)
        elif self.type == "date" and isinstance(raw, str):
            raw = date.fromisoformat(raw) if raw else None
        elif self.type == "url":
            return _url(raw)
        elif self.type == "checkbox" and raw is None:
            return False  # a property nobody set is unchecked
        return self._field.clean(raw)

    def clean(self, raw: Any) -> Any:
        """`coerce` for an edit: refused when the property is read-only."""
        if not self.editable:
            raise ValueError(f"property {self.name!r} is read-only")
        return self.coerce(raw)


def _number(text: str) -> int | float | None:
    text = text.strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        return float(text)


def _url(raw: Any) -> str:
    if raw is None:
        return ""
    if not isinstance(raw, str) or len(raw) > MAX_URL or raw != raw.strip() or any(c.isspace() for c in raw):
        raise ValueError("invalid url")
    if raw and urlsplit(raw).scheme not in URL_SCHEMES:
        raise ValueError(f"a url starts with {', '.join(s + ':' for s in URL_SCHEMES)}")
    return raw


# ---------------------------------------------------------------- the component


def _empty() -> Text:
    return Text(t("transfer.empty"), muted=True, size="sm")


def _read_only(prop: Property, value: Any) -> Any:
    """What a value looks like when it cannot be edited."""
    if value in (None, "", ()):
        return _empty()
    match prop.type:
        case "checkbox":
            return Checkbox(bool(value), "Yes" if value else "No", disabled=True)
        case "select":
            return Badge(prop.show(value), tone="secondary")
        case "multiselect":
            return Row(*(Badge(v, tone="secondary") for v in value), gap=1, wrap=True)
        case "person":
            return Row(Avatar(name=value, size="sm"), Text(value, size="sm"), gap=2, align="center")
        case "url":
            return Link(value, href=value)
        case _:
            return Text(prop.show(value), size="sm")


def _editor(prop: Property, value: Any) -> Node:
    """The editor of a property: a normal form component showing `value`; the caller binds `change`."""
    ask = f"Set {prop.title.lower()}"
    match prop.type:
        case "checkbox":
            return Checkbox(bool(value), "Yes" if value else "No")
        case "date":
            return DatePicker(prop.show(value), placeholder=ask)
        case "select" | "person":
            options = [(o, o) for o in prop.options]
            return Select(value or None, options, placeholder=ask)
        case "multiselect":
            return Combobox(list(value or ()), [(o, o) for o in prop.options], multi=True, placeholder=ask)
        case "number":
            return Input(prop.show(value), type="number", placeholder=ask, debounce=300)
        case "url":
            return Input(value or "", type="url", placeholder=ask, debounce=300)
        case _:
            return Input(value or "", placeholder=ask, debounce=300)


VALUE_WIDTH = "15rem"  # every editor is this wide, so the column lines up


class Properties(Column):
    """Typed key/value rows for the top of a page: `Properties(fields, values, on_change=Page.set_prop)`.

    `fields` are `Property` (or `DataField` of a type properties have: text, number, date, checkbox, select,
    multiselect). `values` maps a field name to its value (a name with no field is ignored; a date is a
    `datetime.date`, a multiselect a tuple). Each row is an icon, the label and an editor of the type: an input, a
    date picker, a checkbox, a select, a combobox with checkable tags, a person (a select of the people in
    `options`) or a url.

    Without `on_change` the block is read-only (badges, avatar, link). With it, an edit calls
    `on_change(state, name, value)` with the value already checked against the field's type and options; anything
    else is refused. `on_add` (a handler `(state)`) adds an "Add property" button below the rows.
    """

    def __init__(
        self,
        fields: Iterable[Property | DataField],
        values: Mapping[str, Any] | None = None,
        on_change: Handler | None = None,
        *,
        on_add: Handler | None = None,
        add_label: str | None = None,
        **props: Any,
    ) -> None:
        props_ = [Property.of(f) for f in fields]
        names = [p.name for p in props_]
        data = dict(values or {})
        if len(set(names)) != len(names) or len(names) > MAX_PROPERTIES:
            raise ValueError(f"Properties: up to {MAX_PROPERTIES} fields with different names")
        rows: list[Node] = [self._row(p, p.coerce(data.get(p.name)), on_change) for p in props_]
        if on_add:
            rows.append(
                Button(pick(add_label, "properties.add"), on_click=on_add, icon="plus", variant="ghost", size="sm")
            )
        super().__init__(*rows, gap=1, **props)

    @staticmethod
    def _row(prop: Property, value: Any, on_change: Handler | None) -> Row:
        label = Row(
            Icon(prop.glyph, size=14), Text(prop.title, muted=True, size="sm", truncate=True), gap=2, align="center"
        )
        label.props["width"] = "9rem"
        if on_change and prop.editable:
            node = _editor(prop, value)
            node.on("change", on_change, prop.name, clean=prop.clean, echo="leave" if isinstance(node, Input) else True)
            node.key = f"prop-{prop.name}"
            if prop.type != "checkbox":
                node.props["width"] = VALUE_WIDTH
            return Row(label, node, align="center", gap=2)
        return Row(label, _read_only(prop, value), align="center", gap=2)
