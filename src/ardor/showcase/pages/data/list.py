"""The List page."""

from __future__ import annotations

from ardor import Avatar, Badge, List, Row, Text

from ...components import demo, page
from ...registry import docs
from .state import DataState

FRUITS = ("Apple", "Banana", "Orange", "Mango", "Grape")


def list_basic(s):
    yield List(FRUITS, on_pick=DataState.pick_fruit, selected=None, width="100%")
    yield Text(f"Picked: {', '.join(s.data.list_names) or 'none'}", muted=True, size="sm")


def list_render(s):
    people = ("Ann Smith", "Ben Lee", "Cara Dunn")
    yield List(
        range(len(people)),
        lambda i: Row(Avatar(name=people[i]), Text(people[i]), Badge("active", tone="success", dot=True), gap=3),
        on_pick=DataState.pick_row,
        selected=s.data.list_sel,
        width="100%",
    )


def list_disabled(s):
    yield List(FRUITS, disabled=lambda fruit: fruit in ("Orange", "Grape"), on_pick=DataState.pick_fruit, width="100%")
    yield Text(
        "Arrows and PageUp/PageDown skip the disabled ones; type a letter to jump to an item.", muted=True, size="sm"
    )


def list_empty():
    yield List([], empty="No tasks here", width="100%")


@docs("data", "List")
def list_doc(s):
    yield page(
        "List",
        "A simple list with choice by click, Enter and arrows. For huge lists, use `Table`.",
        demo(list_basic, "Default", "The item becomes text; `on_pick` receives the item itself.", width=20),
        demo(list_render, "Rich items", "`render(item)` returns any component; `selected` marks one.", width=30),
        demo(list_disabled, "Disabled and type-ahead", "`disabled(item)` blocks the item.", width=30),
        demo(list_empty, "Empty", width=20),
        props={
            "items": "The items, of any type.",
            "render": "Function item -> component or text.",
            "on_pick": "Handler called with the clicked item.",
            "selected": "Index of the marked item.",
            "disabled": "Function item -> bool; items that return True cannot be chosen.",
            "empty": "Text when there are no items.",
        },
    )
