"""The Log page."""

from __future__ import annotations

from ardor import Button, Log, Row

from ...components import demo, page
from ...registry import docs
from .state import DataState


def log_basic(s):
    with Row(gap=2):
        yield Button("New request", size="sm", variant="outline", icon="plus", on_click=DataState.add_log)
        yield Button("Clear", size="sm", variant="ghost", on_click=DataState.clear_log)
    yield Log(s.data.log, follow=True, height=36, width="100%")


def log_text():
    yield Log("Compiling...\nLinking...\nDone in 1.2s", height=24, width="100%")


@docs("data", "Log")
def log_page(s):
    yield page(
        "Log",
        "Lines in a monospaced font, auto-scrolling to the end when new lines arrive.",
        demo(log_basic, "Default", "With `follow=True` (the default) the area follows what arrives.", width=44),
        demo(log_text, "From a text", "A `str` with line breaks works too.", width=30),
        props={
            "lines": "A list of lines or a `str` with line breaks.",
            "follow": "Scrolls to the end by itself when new lines arrive.",
            "on_scroll": "Same as `Scroll`: `on_scroll(state, event)` with a `ScrollEvent`.",
            "height": "Height of the area: a scale number or CSS.",
        },
    )
