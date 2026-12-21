"""The DataView page."""

from __future__ import annotations

from ardor import DataField, DataView, Input, Sheet, Text, ViewSpec, formula_error

from ...components import demo, page
from ...registry import docs
from .database_samples import OWNERS, PEOPLE, PRIORITY, STATUS, TAGS
from .state import DatabaseState

TASK_FIELDS = (
    DataField("title", width=240),
    DataField("status", type="select", options=STATUS, width=130),
    DataField("priority", type="select", options=PRIORITY, width=110),
    DataField("owner", type="select", options=OWNERS, width=100),
    DataField("due", type="date", width=120),
    DataField("hours", type="number", width=90),
    DataField("tags", type="multiselect", options=TAGS, width=170),
    DataField("done", type="checkbox", width=80),
    DataField("cover", hidden=True),
)
TASK_VIEWS = (
    ViewSpec("table"),
    ViewSpec("board", group_by="status"),
    ViewSpec("list", group_by="status"),
    ViewSpec("gallery", cover="cover", fields=("status", "owner", "due")),
    ViewSpec("calendar", date="due"),
)
TASK_LINES = ("status", "priority", "owner", "due", "hours", "tags")


def data_view_tasks(s):
    db = s.database
    yield DataView(
        db.tasks,
        TASK_FIELDS,
        views=TASK_VIEWS,
        view=DatabaseState.view,
        query=DatabaseState.query,
        on_change=DatabaseState.change,
        on_open=DatabaseState.open,
        on_create=DatabaseState.create_task,
        label="Tasks",
        key="tasks",
    )
    row = next((r for r in db.tasks if r["id"] == db.opened), None)
    if row:
        with Sheet(open=DatabaseState.showing, title=row["title"], description="The row, opened with `on_open`."):
            for name in TASK_LINES:
                yield Text(f"{name.capitalize()}: {row[name] or '-'}")


def data_view_links(s):
    db = s.database
    base = ("title", "project", "team", "roles", "hours", "rate")
    text = db.formula.value
    error = formula_error(text, base)
    yield Input(
        db.formula,
        label="Formula of the Total column",
        error=error,
        description="Try: hours * rate, if(hours > 15, hours * rate * 0.9, hours * rate), round(hours / 8)",
        key="formula",
    )
    yield DataView(
        db.work,
        (
            DataField("title", width=140),
            DataField("project", type="relation", to=db.projects, to_label="name", width=120),
            DataField("team", type="relation", to=PEOPLE, to_label="name", many=True, width=130),
            DataField("roles", type="rollup", relation="team", field="role", fn="list", width=130),
            DataField("hours", type="number", width=70),
            DataField("rate", type="money", width=90),
            DataField("total", type="formula", formula=text, format="money", width=110),
        ),
        on_change=DatabaseState.change_work,
        label="Work items",
        key="work",
    )
    yield DataView(
        db.projects,
        (
            DataField("name", width=160),
            DataField("items", type="rollup", reverse=(db.work, "project"), fn="count", width=80),
            DataField("hours", type="rollup", reverse=(db.work, "project"), field="hours", fn="sum", width=80),
            DataField("average", type="rollup", reverse=(db.work, "project"), field="hours", fn="avg", width=90),
            DataField("cost", type="formula", formula="round(hours * 55)", format="money", width=110),
        ),
        on_change=DatabaseState.change_projects,
        label="Projects",
        key="projects",
    )


def data_view_readonly(s):
    yield DataView(
        s.database.tasks,
        TASK_FIELDS,
        views=(ViewSpec("list", group_by="priority"),),
        label="Tasks, read-only",
        key="readonly",
    )


@docs("data", "DataView")
def data_view(s):
    yield page(
        "DataView",
        "One set of rows shown as a table, a board, a list, a gallery or a calendar, with the same search, "
        "filter, sort and group on top. Relations, rollups and formulas make it a small database.",
        demo(
            data_view_tasks,
            "Tasks in five views",
            "Switch the view, search, open Filter, sort and group. The same rows reach every view. Edit a cell, "
            "drag a card to another column or an event to another day: `on_change` gets a `RowChange` checked "
            "against the field. Click a card, a list row or an event (right click a table row) to open it in a "
            "`Sheet`.",
            width=56,
        ),
        demo(
            data_view_links,
            "Projects and tasks",
            "A relation shows the linked rows as tags and edits them in a searchable picker. A rollup sums up "
            "the linked rows (`roles` lists, `hours` of a project adds its items). The Total column is a formula "
            "you type: a wrong one shows why, and a row it cannot compute shows `#ERR`. Numbers a rollup or formula "
            'computes go right, and `format="money"` shows Total and Cost as money.',
            width=56,
        ),
        demo(
            data_view_readonly,
            "Read only",
            "Without `on_change` nothing is edited or dragged. With a plain `view` and no `query` there is no toolbar.",
            width=56,
        ),
        props={
            "rows": "Dicts or objects with a unique `row_key` field.",
            "fields": "List of `DataField(name, label, type, ...)`: text, number, money, date, checkbox, select, "
            "multiselect, relation, rollup and formula. `money` shows as `R$ 1.234,50` in every view; a rollup or "
            "formula takes `format` (`number`, `money`, `percent`) for its result.",
            "views": "List of `ViewSpec(kind, group_by, cover, date, fields)`, one per kind.",
            "view": "The kind shown now: a state field, or a text with `on_view(state, kind)`.",
            "query": "A `DataQuery` (search, filters, sort, group): a state field, or a value with "
            "`on_query(state, query)`. Without a way to write it the toolbar is left out.",
            "row_key": "The field that holds each row's unique key (text or integer).",
            "title": "The field cards and rows use as their name (default: the first text field).",
            "on_change": "Handler `(state, change)`: a `RowChange` already validated for its field; "
            "`change.apply(rows)` writes it.",
            "on_open": "Handler `(state, key)` for a card, a list row, a calendar event or the table row menu.",
            "on_create": "Handler `(state, day)` for a click on an empty calendar day.",
            "label": "Name for screen readers.",
        },
        also=("DataField", "ViewSpec", "DataQuery", "DataFilter", "RowChange", "formula_error"),
    )
