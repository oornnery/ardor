"""The DataView page."""

from __future__ import annotations

from ardor import Button, DataField, DataView, Input, Row, Sheet, Text, TextArea, ViewSpec, formula_error

from ...components import demo, page
from ...registry import docs
from .data_view_plan import data_view_chart, data_view_form, data_view_timeline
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
TASK_LINES = ("status", "priority", "owner", "due", "hours", "tags")


def data_view_tasks(s):
    db = s.database
    yield DataView(
        db.tasks,
        TASK_FIELDS,
        views=db.views,
        view=DatabaseState.view,
        query=DatabaseState.query,
        on_change=DatabaseState.change,
        on_open=DatabaseState.open,
        on_add=DatabaseState.add_task,
        on_delete=DatabaseState.delete_tasks,
        on_views=DatabaseState.set_view_spec,
        label="Tasks",
        key="tasks",
    )
    row = next((r for r in db.tasks if r["id"] == db.opened), None)
    if row:
        with Sheet(open=DatabaseState.showing, title=row["title"], description="The row, opened with `on_open`."):
            for name in TASK_LINES:
                yield Text(f"{name.capitalize()}: {row[name] or '-'}")


def data_view_query(s):
    yield DataView(
        s.database.tasks,
        TASK_FIELDS,
        query=DatabaseState.query_nested,
        on_change=DatabaseState.change,
        label="Tasks, filtered",
        key="nested",
    )


def data_view_big(s):
    yield DataView(
        s.database.big,
        TASK_FIELDS,
        query=DatabaseState.big_query,
        on_change=DatabaseState.change_big,
        on_delete=DatabaseState.delete_big,
        label="Twenty thousand tasks",
        key="big",
    )


def data_view_csv(s):
    db = s.database
    with Row(gap=2, wrap=True):
        yield Button("Export the table", variant="outline", on_click=DatabaseState.export_csv, value=TASK_FIELDS)
        yield Button("Import the text as new rows", on_click=DatabaseState.import_csv, value=TASK_FIELDS)
    yield TextArea(db.csv, rows=7, placeholder="title,status,due,hours\nA new task,To do,2026-12-31,3", key="csv")
    if db.csv_problems:
        yield Text(db.csv_problems, muted=True, size="sm", key="csv-problems")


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
        "One set of rows shown as a table, a board, a list, a gallery, a calendar, a timeline, a form or a chart, "
        "with the same search, "
        "filter, sort and group on top. Relations, rollups and formulas make it a small database.",
        demo(
            data_view_tasks,
            "Tasks in five views",
            "Switch the view, search, open Filter, Sort and Properties. The same rows reach every view. Edit a cell, "
            "drag a card to another column or an event to another day: `on_change` gets a `RowChange` checked "
            "against the field. Add a row with New (a board column or an empty calendar day fills its value in), "
            "tick rows and press Delete (several ask first). Drag a column header edge to resize it (double click "
            "resets), drag a header to move it, hide a field in Properties: `on_views` keeps it. Click a card, a "
            "list row or an event (right click a table row) to open it in a `Sheet`.",
            width=56,
        ),
        demo(
            data_view_query,
            "Filters and sorting",
            "Open Filter: each row is a field, a condition that fits its type, and a value. Groups nest up to three "
            "levels and each has its own And/Or. This query reads: not done, and (high priority or due within a "
            "week). Open Sort to order by several fields, move one up or down, or flip its direction.",
            width=56,
        ),
        demo(
            data_view_timeline,
            "Timeline",
            "A `timeline` view draws each row as a bar from its `start` date to its `end` date, with a day, week or "
            "month scale (saved through `on_views`) and a line on today. Drag a bar to move it, drag an edge to "
            "change its end or its start: `on_change` gets a `RowChange` for the date fields. Pick Group by to make "
            "one lane group per value. Click a bar, or press Enter on it, to open the row. Keys: Up and Down move "
            "between the bars, Alt+Left and Alt+Right move the focused bar by a day, Shift+Alt+Left and Right "
            "change its end. Rows with no start date wait under the chart, in Unscheduled.",
            width=56,
        ),
        demo(
            data_view_form,
            "Form",
            "A `form` view asks for one row: a control for each field (text, number, money, date, checkbox, "
            "select, multi-select; a relation is a searchable picker), with `required=True` fields marked `*`. "
            "Submit checks every field and shows what is wrong under it; when all fit, `on_add` gets the typed "
            "values and the form clears. Computed and read-only fields are left out; `ViewSpec(fields=...)` picks "
            "and orders the rest. It needs `on_add`.",
            width=56,
        ),
        demo(
            data_view_chart,
            "Chart",
            "A `chart` view adds up the rows that search and filter leave: here the hours of the plan by status. "
            "Open Chart to change the type (bar, line, area, pie), the x field, what to add up (hours, budget or "
            "a count of rows), how (sum, average, lowest, highest, count) and a series field that splits the marks; "
            "dates group by month unless you pick day, week or year. `on_views` keeps the settings. Click a mark "
            "(or press Enter on it): the query gets a filter for that value, shown as a chip you click to remove.",
            width=56,
        ),
        demo(
            data_view_big,
            "Twenty thousand rows",
            "A table with more than `WINDOW_ROWS` rows draws only the ones in view, at a fixed row height, and asks "
            "Python for the rest as you scroll: a filter or an edit sends the page a row count, not the rows. Search, "
            "scroll far, edit a cell, use Page Down, tick every row with the header box and press Delete.",
            width=56,
        ),
        demo(
            data_view_csv,
            "CSV",
            "`records_to_csv` writes the table as the view shows it (hidden columns left out, relations as titles, "
            "formulas computed, a text cell that starts with `=`, `+`, `-` or `@` guarded with a `'`). "
            "`csv_to_records` reads text back by header, field by field, and lists the cells that do not fit "
            "instead of raising.",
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
            "formula takes `format` (`number`, `money`, `percent`) for its result. A rollup `fn` is "
            "`count`, `sum`, `avg`, `min`, `max`, `list`, or `earliest` and `latest` for dates. A formula may use "
            "dates (`days(due, today())`) and lists (`join(tags)`).",
            "views": "List of `ViewSpec(kind, group_by, cover, date, fields, hidden, widths, order, start, end, "
            "scale, chart, x, y, agg, series, bucket)`, one per kind: table, board, list, gallery, calendar, "
            "timeline (`start`, `end`, `scale`), form (`fields`) and chart (`chart`, `x`, `y`, `agg`, `series`, "
            "`bucket`). `hidden`, `widths` and `order` are the columns the user changed.",
            "view": "The kind shown now: a state field, or a text with `on_view(state, kind)`.",
            "query": "A `DataQuery` (search, filters, sort, group): a state field, or a value with "
            "`on_query(state, query)`. Without a way to write it the toolbar is left out.",
            "row_key": "The field that holds each row's unique key (text or integer).",
            "title": "The field cards and rows use as their name (default: the first text field).",
            "on_change": "Handler `(state, change)`: a `RowChange` already validated for its field; "
            "`change.apply(rows)` writes it.",
            "on_open": "Handler `(state, key)` for a card, a list row, a calendar event or the table row menu.",
            "on_create": "Handler `(state, day)` for a click on an empty calendar day (wins over `on_add` there).",
            "on_add": "Handler `(state, defaults)` for New (the table, the list, the gallery), a board column's New "
            "button and an empty calendar day. `defaults` holds the column's value or the day; `(state)` also works. "
            "The form view calls it with the typed values of the whole row, and needs it.",
            "on_delete": "Handler `(state, keys)` for the rows deleted from the table (Delete, or the row menu); "
            "more than one row asks first.",
            "on_views": "Handler `(state, spec)` with the `ViewSpec` the user changed (columns resized, moved, "
            "shown or hidden, the timeline scale, the chart settings). With it the toolbar gets a Properties menu.",
            "week_start": "The weekday a week starts on, 0 Monday to 6 Sunday, in the date filters, the charts, the "
            "timeline and the calendar. By default, the one of the app's locale.",
            "label": "Name for screen readers.",
        },
        also=(
            "DataField",
            "ViewSpec",
            "DataQuery",
            "DataFilter",
            "FilterGroup",
            "RowChange",
            "aggregate_records",
            "Aggregation",
            "Category",
            "formula_error",
            "records_to_csv",
            "csv_to_records",
        ),
    )
