"""The timeline view of a `DataView`: the rows as bars on a time axis, a `Gantt` over the filtered records.

The bars, the drag and the keys are the `Gantt`'s own; this module turns records into tasks and a drag back into a
`RowChange`. Rows with no start date wait in an "Unscheduled" list under the chart.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from ...l10n import t
from ...tree import Node, Text
from ..form import ToggleGroup
from ..gantt import MAX_TASKS, Gantt, GanttTask
from ..groups import ItemGroup
from ..layout import Column
from .fields import DataField
from .query import group_records
from .records import Record, RowChange
from .spec import SCALES
from .views import Ctx, _clean_of, new_button, row_item

DEFAULT_SCALE = "week"
SCALE_LABELS = {"day": "dataview.scale_day", "week": "dataview.scale_week", "month": "dataview.scale_month"}


def _day(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    return value if isinstance(value, date) else None


def _task(ctx: Ctx, rec: Record, group: str | None) -> GanttTask | None:
    """The bar of a row, or `None` when it has no start date (or one the chart cannot draw)."""
    spec = ctx.spec
    first = _day(rec.values.get(spec.start))
    if first is None:
        return None
    last = _day(rec.values.get(spec.end)) if spec.end else None
    try:
        return GanttTask(
            str(rec.key),
            ctx.text(rec, ctx.title) or t("whiteboard.untitled"),
            first,
            max(first, last or first),
            group=group,
        )
    except ValueError:
        return None  # a date outside what the chart draws is listed as unscheduled


def _groups(ctx: Ctx) -> list[tuple[str | None, list[Record]]]:
    if not ctx.group:
        return [(None, ctx.recs)]
    return [(label, recs) for _, label, recs in group_records(ctx.recs, ctx.fields[ctx.group]) if recs]


def timeline_change(
    drag: tuple[str, date, date], ids: dict[str, Any], start: DataField, end: DataField | None
) -> RowChange:
    """What `on_change` gets for a bar dragged to `drag = (row, first day, last day)`: the start field, and the end
    field when the view has one."""
    row, first, last = drag
    change = RowChange(ids[row], start.name, start.clean(first))
    if end is None:
        return change
    return RowChange(change.row, change.field, change.value, (RowChange(change.row, end.name, end.clean(last)),))


def _scale_control(ctx: Ctx, scale: str) -> Node:
    options = [(s, t(SCALE_LABELS[s])) for s in SCALES]
    group = ToggleGroup(scale, options, required=True, tooltip=t("dataview.scale"), key="dv-scale")
    return group.on("change", ctx.on_views, clean=lambda raw: ctx.spec.replace(scale=_scale_of(raw)), echo=True)


def _scale_of(raw: Any) -> str:
    if raw not in SCALES:
        raise ValueError("unknown scale")
    return raw


def _unscheduled(ctx: Ctx, rest: list[Record]) -> list[Node]:
    if not rest:
        return []
    head = Text(f"{t('dataview.unscheduled')} · {len(rest)}", muted=True, size="sm", weight="medium", key="dv-unsched")
    return [head, ItemGroup(*[row_item(ctx, r) for r in rest], key="dv-unsched-list")]


def timeline_view(ctx: Ctx) -> Node:
    spec = ctx.spec
    start = ctx.fields[spec.start]
    end = ctx.fields[spec.end] if spec.end else None
    tasks: list[GanttTask] = []
    rest: list[Record] = []
    for label, recs in _groups(ctx):
        for rec in recs:
            task = _task(ctx, rec, label) if len(tasks) < MAX_TASKS else None
            if task is None:
                rest.append(rec)
            else:
                tasks.append(task)
    editable = start.editable and (end is None or end.editable)
    movable = ctx.on_change if editable else None
    chart = Gantt(
        tasks,
        scale="day" if spec.scale == "day" else "month" if spec.scale == "month" else "week",
        first_day=ctx.first_day,
        on_change=movable,
        on_open=ctx.on_open,
        label=ctx.label,
        key="dv-timeline",
    )
    ids = ctx.ids()
    if movable:
        drag = _clean_of(chart, "change")
        chart.on("change", movable, clean=lambda d: timeline_change(drag(d), ids, start, end))
    if ctx.on_open:
        opened = _clean_of(chart, "open")
        chart.on("open", ctx.on_open, clean=lambda d: ids[opened(d)])
    parts: list[Node] = [_scale_control(ctx, spec.scale or DEFAULT_SCALE)] if ctx.on_views else []
    parts += [chart, *_unscheduled(ctx, rest)]
    if ctx.on_add:
        parts.append(new_button(ctx, {}, "dv-new"))
    return Column(*parts, gap=3, key="dv-timeline-box")
