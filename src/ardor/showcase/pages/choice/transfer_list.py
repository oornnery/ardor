"""The TransferList page."""

from __future__ import annotations

from ardor import Column, Text, TransferList

from ...components import demo, page
from ...registry import docs
from .state import ChoiceState

PEOPLE = [
    ("ann", "Ann Smith"),
    ("ben", "Ben Lee"),
    ("cara", "Cara Dunn"),
    ("dan", "Dan Ross"),
    ("eve", "Eve Hall"),
    ("finn", "Finn Cole"),
    ("gina", "Gina Park"),
]


PLANS = [("free", "Free"), ("pro", "Pro"), ("team", "Team"), ("corp", "Enterprise")]


def transfer_basic(s):
    with Column(gap=2):
        yield TransferList(PEOPLE, ChoiceState.chosen)
        names = dict(PEOPLE)
        yield Text("In the group: " + (", ".join(names[v] for v in s.choice.chosen) or "nobody"), muted=True, size="sm")


def transfer_titles(s):
    yield TransferList(
        PLANS,
        s.choice.plans,
        on_change=ChoiceState.set_plans,
        titles=("Plans", "Subscribed"),
        searchable=False,
    )


def transfer_disabled(s):
    yield TransferList(PEOPLE[:4], ("ben",), disabled=True)


@docs("choice", "TransferList")
def transfer_list(s):
    yield page(
        "TransferList",
        "Two lists, the available and the chosen, to move items from one side to the other. Check, search and move.",
        demo(
            transfer_basic,
            "Default",
            "Space checks, Enter moves, arrows navigate. Move all takes what the search leaves in view.",
            width=40,
        ),
        demo(transfer_titles, "Titles and no search", "`on_change` receives the new tuple.", width=40),
        demo(transfer_disabled, "Disabled", width=40),
        props={
            "options": "List of `(value, label)`.",
            "value": "The chosen values, in the order they were added: a state field or a tuple.",
            "on_change": "Receives the new tuple (only values from `options`); replaces the automatic write.",
            "titles": "The two titles: `(available, chosen)`.",
            "searchable": "Shows the search on each side.",
            "disabled": "Turns the lists and the buttons off.",
        },
    )
