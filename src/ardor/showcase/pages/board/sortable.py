"""The Sortable page."""

from __future__ import annotations

from ardor import Button, Card, Column, Input, Row, Sortable, Stat, Text, toast

from ...components import demo, page
from ...registry import docs
from .state import SortState

COLUMNS = (("left", "Left"), ("right", "Right"), ("hidden", "Hidden"))
PHASE_TITLES = {
    "design": "Design the screen",
    "build": "Build it",
    "ship": "Ship it",
    "api": "Write the API",
    "page": "Write the page",
}


def greet(_s) -> None:
    toast("The button inside a card still works", tone="success")


def widget(s, name):
    with Card(pad=4, gap=2, key=name):
        if name == "sales":
            yield Stat("Sales", "$48,200", delta="+12%")
        elif name == "note":
            yield Input(s.sort.note, label="Note")
        else:
            yield Text("Team", weight="semibold")
            yield Text("Ann, Bruno and Carla are online.", muted=True, size="sm")
            yield Button("Say hello", size="sm", variant="outline", on_click=greet)


def sortable_dashboard(s):
    with Row(gap=4, align="start"):
        for key, title in COLUMNS:
            with Column(gap=2, grow=True, key=f"column-{key}"):
                yield Text(title, muted=True, size="sm", weight="medium")
                with Sortable(key=key, group="dashboard", on_move=SortState.move, label=title, gap=3):
                    for name in s.sort.widgets[key]:
                        yield widget(s, name)
    yield Text(s.sort.last, muted=True, size="sm")


def phase_list(s, key, label):
    with Sortable(key=key, group="phases", on_move=SortState.move_phase, label=label):
        for name in s.sort.phases[key]:
            with Card(pad=3, gap=2, key=name):
                yield Text(PHASE_TITLES[name], size="sm", weight="medium")
                if name in s.sort.phases:
                    yield phase_list(s, name, PHASE_TITLES[name])


def sortable_nested(s):
    yield phase_list(s, "plan", "Plan")


@docs("board", "Sortable")
def sortable(s):
    yield page(
        "Sortable",
        "A column that reorders any children by drag or keyboard. Each keyed child gets a grip; the rest of it keeps "
        "working, so a click, typing or selecting text never starts a drag.",
        demo(
            sortable_dashboard,
            "Between containers",
            "Containers with the same `group` exchange items. Keyboard, on a grip: Space picks up and drops, up and "
            "down go through every place, left and right change container, Esc cancels; each step is announced.",
        ),
        demo(
            sortable_nested,
            "Nested",
            "An item may hold another container of the group. It never goes inside itself.",
            width=32,
        ),
        props={
            "children": "Any components. The ones with a `key=` move; one without stays where it is.",
            "key": "The container's key: what a move `into` it, when empty, names.",
            "on_move": "Handler `(state, move)` of the container that receives the item: a `SortMove(key, target, "
            "place)`, with place `before`, `after` or `into`. `move.apply(lists)` returns the new order.",
            "group": "Containers with the same name exchange items; without it, the items stay in this one.",
            "label": "Container name for the announcements and screen readers.",
            "gap": "Space between the items.",
        },
        also=("SortMove",),
    )
