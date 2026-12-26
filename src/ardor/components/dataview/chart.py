"""The chart view of a `DataView`: the shown rows added up by `aggregate_records` and drawn as a bar, line, area or
pie chart. Clicking a mark adds a filter for its x value (and series) to the query; a chip shows it and removes it."""

from __future__ import annotations

from typing import Any

from ...l10n import format_date, t
from ...tree import Node
from ..charts import AreaChart, BarChart, LineChart, PieChart, ValueFormat
from ..form import Button
from ..layout import Column, Row
from ..overlay import Popover
from ..pickers import Select
from .aggregate import Aggregation, Category, aggregate_records, bucket_end, label_of
from .conditions import check_condition
from .dates import first_weekday
from .fields import DataField
from .query import DataFilter, DataQuery
from .spec import AGGS, BUCKETS, CHARTS, COUNT, NUMERIC, ViewSpec
from .views import Ctx, _clean_of

CHART_LABELS = {
    "bar": "dataview.chart_bar",
    "line": "dataview.chart_line",
    "area": "dataview.chart_area",
    "pie": "dataview.chart_pie",
}
AGG_LABELS = {
    "sum": "dataview.agg_sum",
    "avg": "dataview.agg_avg",
    "min": "dataview.agg_min",
    "max": "dataview.agg_max",
    "count": "dataview.agg_count",
}
BUCKET_LABELS = {
    "day": "dataview.scale_day",
    "week": "dataview.scale_week",
    "month": "dataview.scale_month",
    "year": "dataview.bucket_year",
}
ASPECT = 2.4  # the chart is a little wider than tall, to fill the view


# ---------------------------------------------------------------- a mark becomes a filter


def pick_filter(field: DataField, cell: Category, bucket: str) -> DataFilter:
    """The condition that keeps the rows of one category: the day range of a date bucket, the option, the row, the
    number or the text; `empty` for the category with no value."""
    key = cell.key
    if key is None:
        flt = DataFilter(field.name, "empty")
    elif field.type == "date":
        flt = DataFilter(field.name, "range", (key, bucket_end(key, bucket)))
    elif field.type == "checkbox":
        flt = DataFilter(field.name, "checked" if key else "unchecked")
    elif field.type in ("select", "multiselect"):
        flt = DataFilter(field.name, "any_of", (key,))
    elif field.type == "relation":
        flt = DataFilter(field.name, "contains", key)
    else:
        flt = DataFilter(field.name, "eq", key)
    check_condition(flt.op, flt.value, field)
    return flt


def picked_query(q: DataQuery, ctx: Ctx, agg: Aggregation, pick: Any) -> DataQuery:
    """The query with the filters of the mark the user picked: its x category, and its series when there is one."""
    spec = ctx.spec
    by_series = {c.label: i for i, c in enumerate(agg.series)}
    s_at = by_series.get(pick.series, 0) if spec.chart != "pie" else 0
    out = q.with_filter(spec.x, pick_filter(ctx.fields[spec.x], agg.x[pick.index], spec.bucket))
    if spec.series and spec.chart != "pie" and spec.series != spec.x:
        out = out.with_filter(spec.series, pick_filter(ctx.fields[spec.series], agg.series[s_at], spec.bucket))
    return out


# ---------------------------------------------------------------- the filter chips


def _describe(field: DataField, flt: DataFilter, bucket: str) -> str:
    match flt.op:
        case "empty":
            return label_of(field, None, bucket)
        case "any_of":
            return ", ".join(field.show(v) for v in flt.value)
        case "checked" | "unchecked":
            return field.show(flt.op == "checked")
        case "range":
            low, high = flt.value
            if bucket_end(low, bucket) == high:
                return label_of(field, low, bucket)
            return f"{format_date(low)} – {format_date(high)}"
        case _:
            return field.show(flt.value)


def _chips(ctx: Ctx) -> list[Node]:
    spec, q = ctx.spec, ctx.query
    chips = []
    for name in dict.fromkeys(n for n in (spec.x, spec.series) if n):
        flt = q.filter_for(name)
        if flt is None or flt.op not in ("empty", "any_of", "checked", "unchecked", "range", "eq", "contains"):
            continue
        field = ctx.fields[name]
        chip = Button(
            f"{field.title}: {_describe(field, flt, spec.bucket)}",
            icon="x",
            variant="secondary",
            size="sm",
            tooltip=t("dataview.remove_filter"),
            key=f"dv-chip-{name}",
        )
        chips.append(chip.on("click", ctx.write, value=q.with_filter(name, None)))
    return chips


# ---------------------------------------------------------------- the settings popover


def _setting(spec: ViewSpec, ctx: Ctx, name: str, label: str, options: list[tuple[str, str]]) -> Node:
    allowed = [value for value, _ in options]

    def change(raw: Any) -> ViewSpec:
        if raw not in allowed:
            raise ValueError(f"unknown {name}")
        return spec.replace(**{name: raw})

    pick = Select(getattr(spec, name), options, label=label, key=f"dv-chart-{name}")
    return pick.on("change", ctx.on_views, clean=change, echo=True)


def settings_popover(ctx: Ctx) -> Node:
    spec, by_name = ctx.spec, ctx.fields
    shown = [(n, f.title) for n, f in by_name.items() if not f.hidden]
    numbers = [(COUNT, t("dataview.count_rows")), *((n, f.title) for n, f in by_name.items() if f.type in NUMERIC)]
    dated = spec.bucket and "date" in (by_name[spec.x].type, by_name[spec.series].type if spec.series else "")
    controls = [
        _setting(spec, ctx, "chart", t("dataview.chart_type"), [(c, t(CHART_LABELS[c])) for c in CHARTS]),
        _setting(spec, ctx, "x", t("dataview.x_axis"), shown),
        _setting(spec, ctx, "y", t("dataview.y_axis"), numbers),
        _setting(spec, ctx, "agg", t("dataview.aggregate"), [(a, t(AGG_LABELS[a])) for a in AGGS]),
        _setting(spec, ctx, "series", t("dataview.series"), [("", t("dataview.no_series")), *shown]),
    ]
    if dated:
        controls.append(
            _setting(spec, ctx, "bucket", t("dataview.bucket"), [(b, t(BUCKET_LABELS[b])) for b in BUCKETS])
        )
    return Popover(
        Column(*controls, gap=3, width="16rem"),
        trigger_text=t("dataview.chart_settings"),
        trigger_icon="sliders-horizontal",
        variant="outline",
        size="sm",
        key="dv-chart-config",
    )


# ---------------------------------------------------------------- the chart


def _value_format(spec: ViewSpec, by_name: dict[str, DataField]) -> ValueFormat | None:
    """Money and percent fields keep their unit; a count of rows or values is a plain number."""
    if spec.y == COUNT or spec.agg == "count":
        return None
    field = by_name[spec.y]
    return "money" if field.type == "money" else field.format


def _draw(spec: ViewSpec, agg: Aggregation, ctx: Ctx) -> Node:
    labels = [c.label for c in agg.x]
    on_pick, fmt = ctx.write, _value_format(spec, ctx.fields)
    if spec.chart == "pie":
        totals = [max(0.0, sum(row[i] for row in agg.values)) for i in range(len(labels))]
        return PieChart(
            dict(zip(labels, totals, strict=True)),
            legend=True,
            format=fmt,
            on_pick=on_pick,
            label=ctx.label,
            key="dv-chart",
        )
    data = {c.label: list(row) for c, row in zip(agg.series, agg.values, strict=True)}
    chart = {"bar": BarChart, "line": LineChart}.get(spec.chart, AreaChart)
    return chart(
        data,
        labels,
        legend=bool(spec.series),
        aspect=ASPECT,
        format=fmt,
        on_pick=on_pick,
        label=ctx.label,
        key="dv-chart",
    )


def chart_view(ctx: Ctx) -> Node:
    spec = ctx.spec
    series = spec.series if spec.chart != "pie" else ""
    agg = aggregate_records(
        ctx.recs,
        ctx.fields,
        spec.x,
        spec.y,
        spec.agg,
        series or None,
        bucket=spec.bucket,
        week_start=first_weekday(ctx.week_start),
    )
    bar: list[Node] = [settings_popover(ctx)] if ctx.on_views else []
    bar += _chips(ctx) if ctx.write else []
    parts: list[Node] = [Row(*bar, gap=2, wrap=True, align="center", key="dv-chart-bar")] if bar else []
    if agg.x:
        chart = _draw(spec, agg, ctx)
        if ctx.write:
            inner = _clean_of(chart, "pick")
            chart.on("pick", ctx.write, clean=lambda d: picked_query(ctx.query, ctx, agg, inner(d)))
        parts.append(chart)
    return Column(*parts, gap=3, key="dv-chart-box")
