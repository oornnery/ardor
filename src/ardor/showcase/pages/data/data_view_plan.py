"""The DataView demos over one project plan: the timeline, the form and the chart view."""

from __future__ import annotations

from ardor import DataField, DataView, Text

from .database_samples import OWNERS, PROJECTS, STATUS, TAGS
from .state import DatabaseState

PLAN_FIELDS = (
    DataField("title", required=True, width=200),
    DataField("status", type="select", options=STATUS, width=120),
    DataField("owner", type="select", options=OWNERS, width=90),
    DataField("start", type="date", required=True, width=110),
    DataField("end", type="date", width=110),
    DataField("hours", type="number", width=80),
    DataField("budget", type="money", width=100),
    DataField("project", type="relation", to=PROJECTS, to_label="name", width=120),
    DataField("tags", type="multiselect", options=TAGS, width=150),
    DataField("done", type="checkbox", width=70),
)


def _spec(s, kind: str):
    return [v for v in s.database.plan_views if v.kind == kind]


def data_view_timeline(s):
    db = s.database
    yield DataView(
        db.plan,
        PLAN_FIELDS,
        views=_spec(s, "timeline"),
        query=DatabaseState.plan_query,
        on_change=DatabaseState.change_plan,
        on_open=DatabaseState.open_plan,
        on_add=DatabaseState.add_plan,
        on_views=DatabaseState.set_plan_spec,
        label="Plan, timeline",
        key="timeline",
    )
    row = next((r for r in db.plan if r["id"] == db.plan_opened), None)
    if row:
        yield Text(f"Opened: {row['title']}", muted=True, size="sm", key="timeline-opened")


def data_view_form(s):
    db = s.database
    yield DataView(
        db.plan,
        PLAN_FIELDS,
        views=_spec(s, "form"),
        on_add=DatabaseState.add_plan,
        label="Plan, new step",
        key="plan-form",
    )
    yield Text(f"Steps in the plan: {len(db.plan)}", muted=True, size="sm", key="plan-count")


def data_view_chart(s):
    db = s.database
    yield DataView(
        db.plan,
        PLAN_FIELDS,
        views=_spec(s, "chart"),
        query=DatabaseState.chart_query,
        on_views=DatabaseState.set_plan_spec,
        label="Plan, chart",
        key="plan-chart",
    )
