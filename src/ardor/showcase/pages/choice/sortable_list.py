"""The SortableList page."""

from __future__ import annotations

from ardor import Column, SortableList, Text

from ...components import demo, page
from ...registry import docs
from .state import ChoiceState

CODECS = [("opus", "Opus"), ("g722", "G.722"), ("pcmu", "PCMU"), ("pcma", "PCMA"), ("ilbc", "iLBC")]


def sortable_basic(s):
    yield SortableList(ChoiceState.codecs, CODECS, label="Codecs, from preferred to last")
    names = dict(CODECS)
    yield Text(" > ".join(names[c] for c in s.choice.codecs) or "none", muted=True, size="sm")


def sortable_description(s):
    with Column(gap=2):
        yield SortableList(
            ChoiceState.codecs,
            CODECS,
            label="Order of attempts",
            description="Drag by the handle or use ↑ and ↓. The × removes; the + puts it back.",
        )


def sortable_disabled(s):
    yield SortableList(("opus", "g722"), CODECS, label="Fixed order", disabled=True)


@docs("choice", "SortableList")
def sortable_list(s):
    yield page(
        "SortableList",
        "A list reordered by dragging. The value is the tuple of the chosen ones, in order.",
        demo(sortable_basic, "Default", "Options left out become chips with +.", width=24),
        demo(sortable_description, "With a description", "Shares the field with the demo above.", width=24),
        demo(sortable_disabled, "Disabled", width=24),
        props={
            "target": "A field with the tuple of the chosen ones, in order.",
            "options": "List of `(value, label)`.",
            "label": "Label above the list.",
            "description": "Hint below.",
            "on_change": "Handler that receives the tuple; replaces the automatic write.",
            "disabled": "Turns the list off.",
        },
    )
