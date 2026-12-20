"""The Scroll page."""

from __future__ import annotations

from ardor import Badge, Button, Column, Row, Scroll, Text

from ...components import BOX, demo, page
from ...registry import docs
from .state import LayoutState


def scroll_basic():
    with Scroll(height=36, width="100%", pad=3, css=BOX), Column(gap=2):
        for n in range(1, 13):
            yield Text(f"Order #{1000 + n} · ${n * 87}.90", size="sm")


def scroll_follow(s):
    with Row(gap=2):
        yield Button("Add line", size="sm", variant="outline", icon="plus", on_click=LayoutState.add_line)
        yield Button("Clear", size="sm", variant="ghost", on_click=LayoutState.clear_lines)
    with Scroll(follow=True, height=28, width="100%", pad=3, css=BOX), Column(gap=1):
        for line in s.layout.lines:
            yield Text(line, mono=True, size="xs")


def scroll_watch(s):
    with Row(gap=2, align="center"):
        yield Button("Add line", size="sm", variant="outline", icon="plus", on_click=LayoutState.add_line)
        yield Badge("Following" if s.layout.following else "Paused", variant="secondary")
    watch = {"follow": s.layout.following, "on_scroll": LayoutState.watch_scroll}
    with Scroll(**watch, height=28, width="100%", pad=3, css=BOX), Column(gap=1):
        for line in s.layout.lines:
            yield Text(line, mono=True, size="xs")


@docs("layout", "Scroll")
def scroll_page(s):
    yield page(
        "Scroll",
        "An area with its own scrolling. Give it a height and whatever exceeds it scrolls inside the box.",
        demo(scroll_basic, "Default", width=26),
        demo(
            scroll_follow,
            "Follow the end",
            "With `follow=True` the area follows new lines, like a terminal.",
            width=30,
        ),
        demo(
            scroll_watch,
            "Know where it is",
            "`on_scroll` receives a `ScrollEvent`: scrolling up pauses following, going back to the end resumes it.",
            width=30,
        ),
        props={
            "follow": "Keeps the scroll at the end when new content arrives.",
            "on_scroll": "`on_scroll(state, event)` with `top`, `at_top` and `at_bottom`: every 100 ms "
            "while scrolling, and at once on reaching an edge or leaving it.",
            "height": "Height of the area: a number on the scale or CSS. Without a height, it grows with the content.",
            "pad": "Inner padding.",
        },
    )
