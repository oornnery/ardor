"""The form view of a `DataView`: one field per `DataField`, a Submit that sends a new row to `on_add`.

The page keeps what is typed (the fields have no handler of their own) and sends it all at Submit. What arrives is
checked here, field by field, against the `DataField`: required, number, date, option. A field that fails shows its
message under it; when all pass, `on_add(state, values)` gets the typed values and the form clears.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import date
from typing import Any, NamedTuple

from ..effects import deliver
from ..effects_page import send
from ..l10n import t
from ..tree import Node
from .dataview_fields import MAX_TEXT, DataField
from .dataview_views import Ctx
from .form import Button, Checkbox, Input
from .layout import Column
from .pickers import Combobox, DatePicker, Select

FORM_KEY = "dv-form"
MAX_CHOICES = 1000  # options one field of the form may send back
REQUIRED = "dataview.required"
BAD_NUMBER = "dataview.invalid_number"
BAD_DATE = "dataview.invalid_date"
BAD_CHOICE = "dataview.invalid_choice"
BAD_TEXT = "dataview.invalid_text"
BAD_BY_TYPE = {"text": BAD_TEXT, "number": BAD_NUMBER, "money": BAD_NUMBER, "date": BAD_DATE}


class _DvForm(Node):
    kind = "dvform"


class Draft(NamedTuple):
    """What a Submit holds after the check: the typed `values` of the form's fields and the `errors` (a message
    by field name)."""

    values: dict[str, Any]
    errors: dict[str, str]


def form_fields(ctx: Ctx) -> list[DataField]:
    """The fields the form asks for: the view's own `fields`, or every stored one; never a computed, hidden or
    read-only one."""
    names = ctx.spec.fields or tuple(ctx.fields)
    return [f for n in names if (f := ctx.fields[n]).editable and not f.hidden and n not in ctx.spec.hidden]


def _number(raw: Any) -> int | float | None:
    if raw in (None, ""):
        return None
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        raise ValueError(BAD_NUMBER)
    try:
        number = float(raw)
    except ValueError:
        raise ValueError(BAD_NUMBER) from None
    if not math.isfinite(number):
        raise ValueError(BAD_NUMBER)
    return int(number) if number.is_integer() else number


def _day(raw: Any) -> date | None:
    if raw in (None, ""):
        return None
    if not isinstance(raw, str):
        raise ValueError(BAD_DATE)
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise ValueError(BAD_DATE) from None


def _choices(field: DataField, raw: Any) -> Any:
    """The keys a select, multiselect or relation sent (they come back as the options' own values)."""
    known = {str(k): k for k, _ in field.choices()}
    items = [] if raw in (None, "") else list(raw) if isinstance(raw, (list, tuple)) else [raw]
    if len(items) > MAX_CHOICES or not all(isinstance(i, (str, int)) and str(i) in known for i in items):
        raise ValueError(BAD_CHOICE)
    keys = [known[str(i)] for i in items]
    return tuple(keys) if field.type == "multiselect" or field.many else (keys[0] if keys else None)


def typed(field: DataField, raw: Any) -> Any:
    """The value of `field` from what the page sent; `ValueError(label key)` when it is missing or does not fit."""
    match field.type:
        case "number" | "money":
            value: Any = _number(raw)
        case "date":
            value = _day(raw)
        case "checkbox":
            value = raw is True
        case "select" | "multiselect" | "relation":
            value = _choices(field, raw)
        case _:
            value = raw if raw is not None else ""
    if field.required and value in (None, "", ()):
        raise ValueError(REQUIRED)
    try:
        return field.clean(value)
    except ValueError:
        raise ValueError(BAD_BY_TYPE.get(field.type, BAD_CHOICE)) from None


def check_draft(fields: Sequence[DataField], raw: Any) -> Draft:
    """Check what a Submit sent (`{field name: value}`); `ValueError` if it is not that shape at all."""
    names = {f.name for f in fields}
    if not isinstance(raw, dict) or not set(raw) <= names:
        raise ValueError("invalid form")
    if any(isinstance(v, str) and len(v) > MAX_TEXT for v in raw.values()):
        raise ValueError("invalid form")
    values: dict[str, Any] = {}
    errors: dict[str, str] = {}
    for field in fields:
        try:
            values[field.name] = typed(field, raw.get(field.name))
        except ValueError as exc:
            errors[field.name] = t(str(exc))
    return Draft(values, errors)


def _control(field: DataField) -> Node:
    label = f"{field.title} *" if field.required else field.title
    key = f"dvf-{field.name}"
    pick = t("dataview.choose")
    match field.type:
        case "number" | "money":
            return Input("", type="number", label=label, key=key)
        case "date":
            return DatePicker("", label=label, key=key)
        case "checkbox":
            return Checkbox(False, label, key=key)
        case "select":
            return Select(None, field.choices(), label=label, placeholder=pick, key=key)
        case "multiselect" | "relation":
            many = field.type == "multiselect" or field.many
            return Combobox(None, field.choices(), multi=many, label=label, placeholder=pick, key=key)
        case _:
            return Input("", label=label, key=key)


def form_view(ctx: Ctx) -> Node:
    fields = form_fields(ctx)
    on_add = ctx.on_add

    def submit(state: Any, draft: Draft) -> None:
        if draft.errors:
            send(FORM_KEY, "errors", {"errors": draft.errors, "message": t("dataview.form_fix")})
            return
        if on_add is not None:
            deliver(on_add, draft.values)
        send(FORM_KEY, "saved", t("dataview.form_saved"))

    body = Column(
        *[_control(f) for f in fields], Button(t("dataview.form_submit"), submit=True, key="dv-submit"), gap=4
    )
    form = _DvForm(body, label=ctx.label, key=FORM_KEY)
    return form.on("submit", submit, clean=lambda raw: check_draft(fields, raw))
