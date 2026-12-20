"""The ButtonGroup page."""

from __future__ import annotations

from ardor import Button, ButtonGroup, Input, Select, Separator, Text

from ...components import demo, page
from ...registry import docs
from .state import ActionsState


def group_basic(s):
    with ButtonGroup(label="Period"):
        for span, label in (("day", "Day"), ("week", "Week"), ("month", "Month")):
            variant = "secondary" if s.actions.span == span else "outline"
            yield Button(label, variant=variant, on_click=ActionsState.pick_span, value=span, key=span)
    yield Text(f"Period: {s.actions.span}", muted=True, size="sm")


def group_vertical(s):
    with ButtonGroup(orientation="vertical", label="Actions"):
        yield Button("Copy", icon="copy", variant="outline")
        yield Button("Move", icon="folder-input", variant="outline")
        yield Button("Delete", icon="trash-2", variant="outline")


def group_mixed(s):
    with ButtonGroup(label="Search"):
        yield Input(s.inputs.search, placeholder="Search...")
        yield Button(icon="search", variant="outline", tooltip="Search")


def group_select(s):
    with ButtonGroup(label="Export"):
        yield Button("Export", variant="outline")
        yield Separator()
        yield Select(ActionsState.period, [("day", "Today"), ("month", "Month"), ("year", "Year")])


@docs("actions", "ButtonGroup")
def button_group(s):
    yield page(
        "ButtonGroup",
        "Controls joined on one edge: buttons, fields, selects and separators.",
        demo(group_basic, "Default"),
        demo(group_vertical, "Vertical", '`orientation="vertical"` stacks the buttons.'),
        demo(group_mixed, "With a field", "An `Input` and a `Button` share one edge.", width=22),
        demo(group_select, "With select and separator"),
        props={
            "orientation": "`horizontal` (default) or `vertical`.",
            "label": "Group name for screen readers.",
        },
    )
