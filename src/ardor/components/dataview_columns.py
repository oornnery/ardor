"""The "Properties" menu of a `DataView`: one switch per field to show or hide it in the current view. A change is
a new `ViewSpec` (its `hidden` list) that the app keeps."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..l10n import t
from ..tree import Node
from .dataview_fields import DataField
from .dataview_spec import ViewSpec
from .form import Switch
from .layout import Column
from .overlay import Popover

type Handler = Callable[..., Any]


def _flip(spec: ViewSpec, by_name: dict[str, DataField], name: str, raw: Any) -> ViewSpec:
    if not isinstance(raw, bool):
        raise ValueError("a switch sends true or false")
    hidden = {*spec.hidden} - {name} if raw else {*spec.hidden, name}
    return spec.replace(hidden=tuple(n for n in by_name if n in hidden))


def properties_popover(spec: ViewSpec, by_name: dict[str, DataField], title: str, write: Handler) -> Node:
    """The button and the list of fields. The title field has no switch off: a row always has its name."""
    rows = []
    for name, field in by_name.items():
        if field.hidden:
            continue
        flip = Switch(name not in spec.hidden, field.title, disabled=name == title or None, key=f"dv-prop-{name}")
        rows.append(flip.on("change", write, clean=lambda raw, n=name: _flip(spec, by_name, n, raw)))
    shown = sum(1 for n, f in by_name.items() if not f.hidden and n not in spec.hidden)
    return Popover(
        Column(*rows, gap=3, width="16rem"),
        trigger_text=t("dataview.properties_count", count=shown) if spec.hidden else t("dataview.properties"),
        trigger_icon="sliders-horizontal",
        variant="outline",
        size="sm",
        key="dv-props",
    )
