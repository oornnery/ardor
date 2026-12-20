"""The "New task" drawer: opened from the page header on every page."""

from __future__ import annotations

from ardor import Button, DatePicker, Drawer, Form, Grid, Input, Row, Select, TimePicker

from ..data import TAGS, TODAY
from ..state import Projects


def task_drawer(s: Projects):
    with (
        Drawer(
            open=s.drawer,
            on_change=Projects.set_drawer,
            title="New task",
            description="It goes into the To do column.",
            key="task-drawer",
        ),
        Form(on_submit=Projects.create_task, key="task-form"),
    ):
        yield Input(
            s.title,
            label="Title",
            placeholder="E.g. Fix the cart layout",
            error=s.errors[0] or None,
            key="task-title",
        )
        with Grid(cols=2, gap=3):
            yield Select(Projects.assignee, [(n, n) for n in s.members], label="Assignee", key="task-assignee")
            yield Select(Projects.tag, [(t, t) for t in TAGS], label="Type", key="task-tag")
            yield DatePicker(
                Projects.due,
                min=TODAY.isoformat(),
                label="Due date",
                placeholder="mm/dd/yyyy",
                error=s.errors[1] or None,
                key="task-due",
            )
            yield TimePicker(Projects.at, step=15, label="Time", key="task-time")
        with Row(justify="end", gap=2):
            yield Button("Cancel", variant="outline", on_click=Projects.set_drawer, value=False)
            yield Button("Create task", icon="plus", submit=True, key="create-task")
