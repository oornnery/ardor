"""The Pagination page."""

from __future__ import annotations

from ardor import Column, Pagination, Text

from ...components import demo, page
from ...registry import docs
from .state import DataState


def pagination_basic(s):
    first = (s.data.page - 1) * 5
    with Column(gap=1):
        for n in range(first, first + 5):
            yield Text(f"Order #{1000 + n}", size="sm", key=f"p{n}")
    yield Pagination(DataState.page, pages=12)


def pagination_few(s):
    yield Pagination(DataState.page_small, pages=4)


def pagination_handler(s):
    yield Pagination(1, pages=6, on_change=DataState.pick_row)
    yield Text(f"Last index received: {s.data.list_sel}", muted=True, size="sm")


@docs("data", "Pagination")
def pagination_page(s):
    yield page(
        "Pagination",
        "Numbered pages with previous and next, and an ellipsis when there are many.",
        demo(pagination_basic, "Default", "`Pagination(State.field, pages=12)` reads and writes the page by itself."),
        demo(pagination_few, "Few pages"),
        demo(
            pagination_handler,
            "With a handler",
            "`on_change` receives the chosen number, replacing the automatic write.",
        ),
        props={
            "target": "The `int` field with the current page (starts at 1).",
            "pages": "How many pages there are.",
            "on_change": "Handler that receives the page.",
        },
    )
