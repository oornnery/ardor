"""The Select page."""

from __future__ import annotations

from ardor import Button, Select, Text

from ...components import demo, page
from ...registry import docs
from .state import CITIES, InputsState

FOODS = [
    ("Fruits", [("apple", "Apple"), ("pear", "Pear"), ("fig", "Fig", {"disabled": True})]),
    ("Vegetables", [("carrot", "Carrot"), ("beet", "Beet")]),
    ("Ungrouped", [("rice", "Rice")]),
]


def select_basic(s):
    yield Select(
        InputsState.country,
        [("us", "United States"), ("ca", "Canada"), ("gb", "United Kingdom"), ("au", "Australia")],
        label="Country",
        placeholder="Pick a country",
    )
    yield Text(f"Country: {s.inputs.country or 'none'}", muted=True, size="sm")


def select_dots(s):
    yield Select(
        InputsState.status,
        [
            ("ok", "Operational", "dot:success"),
            ("slow", "Slow", "dot:warning"),
            ("down", "Down", "dot:destructive"),
        ],
        label="Status",
    )


def select_groups(s):
    yield Select(InputsState.food, FOODS, label="Food", placeholder="Pick a dish")
    yield Text("Fig is disabled.", muted=True, size="sm")


def select_small(s):
    yield Select(InputsState.status, [("ok", "Operational"), ("slow", "Slow")], label="Status", size="sm")


def select_dynamic(s):
    cities = CITIES if s.inputs.all_cities else CITIES[:3]
    yield Select(InputsState.city_pick, cities, label="City", placeholder="Pick", max_height="8rem")
    yield Button(
        "Only 3 cities" if s.inputs.all_cities else "Show all",
        variant="outline",
        size="sm",
        on_click=InputsState.toggle_cities,
    )


def select_error(s):
    yield Select(None, [("a", "Option A")], label="Category", placeholder="Pick", error="Pick a category.")


def select_disabled(s):
    yield Select("us", [("us", "United States")], label="Country", disabled=True)


@docs("inputs", "Select")
def select(s):
    yield page(
        "Select",
        "A dropdown list with keyboard and screen reader support. The third item of an option is an "
        "icon or `dot:<tone>`.",
        demo(select_basic, "Default", width=20),
        demo(select_dots, "With status dot", width=20),
        demo(select_groups, "Groups and disabled option", '`("Group", [options])` and `{"disabled": True}`.', width=20),
        demo(select_small, "Small size", width=20),
        demo(
            select_dynamic,
            "Changing options",
            "The open list follows Python; `max_height` makes it scroll.",
            width=20,
        ),
        demo(select_error, "With error", width=20),
        demo(select_disabled, "Disabled", width=20),
        props={
            "target": "The field with the chosen value.",
            "options": 'List of `(value, label)`, with an icon as the third item and `{"disabled": True}` as the last; '
            '`("Group", [options])` groups.',
            "placeholder": "Text when nothing is chosen.",
            "label": "Label above.",
            "description": "Hint below.",
            "error": "Error message.",
            "size": '`"md"` (default) or `"sm"`.',
            "max_height": "Maximum height of the list (CSS, like `12rem`); beyond it, it scrolls.",
            "on_change": "Handler that receives the value; replaces the automatic write.",
            "disabled": "Turns the selector off.",
        },
    )
