"""The Tags page."""

from __future__ import annotations

from ardor import Tags, Text

from ...components import demo, page
from ...registry import docs
from .state import ChoiceState


def tags_basic(s):
    yield Tags(ChoiceState.tags, label="Tags", placeholder="Type and press Enter")
    yield Text(f"{len(s.choice.tags)} tags: {', '.join(s.choice.tags) or 'none'}", muted=True, size="sm")


def tags_description(s):
    yield Tags(
        ChoiceState.recipients,
        label="Recipients",
        placeholder="name@example.com",
        description="Backspace on an empty field removes the last one.",
    )


def tags_disabled(s):
    yield Tags(("launch", "urgent"), label="Labels", disabled=True)


@docs("choice", "Tags")
def tags(s):
    yield page(
        "Tags",
        "Editable tags: Enter adds, the × (or Backspace on an empty field) removes.",
        demo(tags_basic, "Default", "The value is a tuple of texts, with no duplicates.", width=22),
        demo(tags_description, "With a description", width=22),
        demo(tags_disabled, "Disabled", width=22),
        props={
            "target": "A field with the tuple of tags.",
            "label": "Label above the field.",
            "placeholder": "Hint text when the field is empty.",
            "description": "Hint below.",
            "error": "Error message.",
            "on_change": "Handler that receives the tuple; replaces the automatic write.",
            "disabled": "Turns the field off.",
        },
    )
