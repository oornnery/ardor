"""The Rating page."""

from __future__ import annotations

from ardor import Rating, Text

from ...components import demo, page
from ...registry import docs
from .state import ChoiceState


def rating_basic(s):
    yield Rating(ChoiceState.stars, label="Rating")
    yield Text(f"{s.choice.stars} of 5 stars", muted=True, size="sm")


def rating_max(s):
    yield Rating(ChoiceState.nps, max=10, label="From 0 to 10, how likely are you to recommend the product?")


def rating_disabled(s):
    yield Rating(4, label="Average score", disabled=True)


@docs("choice", "Rating")
def rating(s):
    yield page(
        "Rating",
        "Stars from 0 to `max`. Clicking the marked star resets the score.",
        demo(rating_basic, "Default"),
        demo(rating_max, "Larger scale", "`max=10` draws ten stars."),
        demo(rating_disabled, "Read only"),
        props={
            "target": "An integer field with the score.",
            "max": "How many stars.",
            "label": "Control name for screen readers.",
            "on_change": "Handler that receives the score; replaces the automatic write.",
            "disabled": "Turns the control off.",
        },
    )
