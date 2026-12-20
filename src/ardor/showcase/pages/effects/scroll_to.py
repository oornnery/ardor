"""The scroll_to page."""

from __future__ import annotations

from ardor import Button, Row, Scroll, Text

from ...components import demo, page
from ...registry import docs
from .state import SysState

ROWS = tuple(f"Order #{1000 + n}" for n in range(1, 13))


def scroll_basic(s):
    with Row(gap=2):
        yield Button("Go to the last", icon="arrow-down", variant="outline", on_click=SysState.jump, value="fx-last")
        yield Button("Back to the first", icon="arrow-up", variant="outline", on_click=SysState.jump, value="fx-first")
    with Scroll(
        css={"height": "9rem", "width": "100%", "border": "1px solid var(--border)", "border-radius": "var(--radius)"}
    ):
        for n, row in enumerate(ROWS):
            key = "fx-first" if n == 0 else "fx-last" if n == len(ROWS) - 1 else None
            yield Text(row, css={"padding": ".5rem 1rem"}, key=key)


@docs("effects", "scroll_to")
def scroll_to_page(s):
    yield page(
        "scroll_to",
        "Scrolls to the component with that `key=`.",
        demo(scroll_basic, "Default", "Two buttons, two `key=`s.", width=22),
        props={"key": "The component `key=`."},
    )
