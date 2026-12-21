"""The ToggleGroup page."""

from __future__ import annotations

from ardor import Text, ToggleGroup

from ...components import demo, page
from ...registry import docs
from .state import ActionsState


def togglegroup_single(s):
    yield ToggleGroup(
        ActionsState.align,
        [("left", "Left", "align-left"), ("center", "Center", "align-center"), ("right", "Right", "align-right")],
        label="Alignment",
    )
    yield Text(f"Alignment: {s.actions.align or 'none'}", muted=True, size="sm")


def togglegroup_required(s):
    yield ToggleGroup(ActionsState.view, [("day", "Day"), ("month", "Month"), ("year", "Year")], required=True)
    yield Text(f"View: {s.actions.view}", muted=True, size="sm")


def togglegroup_multi(s):
    yield ToggleGroup(
        ActionsState.formats,
        [("bold", "Bold", "bold"), ("italic", "Italic", "italic"), ("underline", "Underline", "underline")],
        multi=True,
        label="Format",
    )
    yield Text(f"Selected: {', '.join(s.actions.formats) or 'none'}", muted=True, size="sm")


def togglegroup_text(s):
    yield ToggleGroup(ActionsState.layout, [("list", "List"), ("grid", "Grid"), ("board", "Board")])


def togglegroup_disabled(s):
    yield ToggleGroup("list", [("list", "List"), ("grid", "Grid")], disabled=True)


@docs("actions", "ToggleGroup")
def toggle_group(s):
    yield page(
        "ToggleGroup",
        "A group of toggles, like a segmented control: one choice or several.",
        demo(
            togglegroup_single,
            "One choice",
            "The value is the option's; clicking the active one clears it (the value becomes `None`).",
        ),
        demo(
            togglegroup_required,
            "Required choice",
            'With `required=True`, clicking the active option does not clear it, like Radix `type="single"`.',
        ),
        demo(togglegroup_multi, "Several choices", "With `multi=True` the value is a tuple."),
        demo(togglegroup_text, "Text only"),
        demo(togglegroup_disabled, "Disabled"),
        props={
            "target": "The field with the choice (or the tuple, with `multi`).",
            "options": "List of `(value, label)` or `(value, label, icon)`.",
            "multi": "Allows several; the value becomes a tuple.",
            "required": "Exactly one choice: clicking the active option does not clear it.",
            "label": "Group name for screen readers.",
            "on_change": "Handler that receives the value; replaces the automatic write.",
            "disabled": "Turns all off.",
        },
    )
