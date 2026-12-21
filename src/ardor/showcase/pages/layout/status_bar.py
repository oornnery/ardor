"""The StatusBar page."""

from __future__ import annotations

from ardor import Badge, Button, Column, Spacer, StatusBar, Text, TextArea, text_stats

from ...components import BOX, demo, page
from ...registry import docs
from .state import LayoutState


def statusbar_basic():
    with Column(width="100%", css=BOX), StatusBar():
        yield Badge("Connected", tone="outline", dot="success")
        yield Text("Line 42, column 8")
        yield Spacer()
        yield Text("UTF-8")
        yield Text("Python 3.14")


def statusbar_counter(s):
    with Column(width="100%", css=BOX), StatusBar():
        yield Text("1,284 items")
        yield Text("3 selected")
        yield Spacer()
        yield Button("Refresh", size="sm", variant="ghost", on_click=LayoutState.add_line)
        yield Text(f"{len(s.layout.lines)} events in the log")


def statusbar_words(s):
    words, chars, minutes = text_stats(s.layout.words_text.value)
    yield TextArea(s.layout.words_text, rows=3)
    with Column(width="100%", css=BOX), StatusBar():
        yield Text(f"{words} words")
        yield Text(f"{chars} characters")
        yield Spacer()
        yield Text(f"{minutes} min read")


@docs("layout", "StatusBar")
def status_bar_page(s):
    yield page(
        "StatusBar",
        "A thin bar at the bottom of the window, for counters, connection and the state of what is open.",
        demo(statusbar_basic, "Default", width=40),
        demo(statusbar_counter, "With action", "Takes small buttons; the `Spacer` separates the sides.", width=40),
        demo(
            statusbar_words,
            "Word count",
            "`text_stats(text)` gives `(words, characters, minutes)`; it also takes the blocks of a `BlockEditor`.",
            width=40,
        ),
        props={"gap": "Space between items (default: 1rem)."},
        also=("text_stats",),
    )
