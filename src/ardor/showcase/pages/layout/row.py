"""The Row page."""

from __future__ import annotations

from ardor import Avatar, Badge, Button, Column, Row, Text

from ...components import demo, page
from ...registry import docs
from .state import LayoutState


def row_basic():
    with Row(gap=3):
        yield Avatar(name="Ann Smith")
        yield Text("Ann Smith", weight="medium")
        yield Badge("Admin", tone="secondary")


def row_between(s):
    with Row(justify="between", width="100%"):
        yield Text("Pro plan", weight="medium")
        yield Button("Change plan", size="sm", variant="outline", on_click=LayoutState.notify, value="Plan changed")


def row_align():
    with Row(gap=3, align="start"):
        yield Avatar(name="Ben Lee")
        with Column(gap=0):
            yield Text("Ben Lee", weight="medium")
            yield Text("ben@example.com", muted=True, size="sm")


def row_wrap():
    with Row(wrap=True, gap=2):
        for tag in ("python", "desktop", "shadcn", "webview", "state", "components", "themes", "shortcuts"):
            yield Badge(tag, tone="secondary")


@docs("layout", "Row")
def row_page(s):
    yield page(
        "Row",
        "Children side by side. When they do not fit, they wrap to a new line with `wrap`.",
        demo(row_basic, "Default", "`gap` uses the scale where 4 = 1rem; children are centered vertically."),
        demo(
            row_between,
            "Distribute",
            '`justify="between"` pushes the first child to one side and the last to the other.',
            width=26,
        ),
        demo(row_align, "Align to the top", '`align="start"` pins the children to the top instead of centering them.'),
        demo(row_wrap, "Line wrap", "With `wrap=True` what does not fit moves to the next line.", width=20),
        props={
            "gap": 'Space between children: a number on the scale (4 = 1rem) or CSS (`"12px"`).',
            "wrap": "Wraps to a new line when the children do not fit.",
            "align": "Alignment on the cross axis: `start`, `center`, `end`, `stretch`, `baseline`.",
            "justify": "Distribution on the main axis: `start`, `center`, `end`, `between`, `around`, `evenly`.",
            "grow": "Takes the free space of the parent.",
            "pad": "Inner padding, on the same scale as `gap`.",
            "max_width": 'The most it grows: px (a number) or a CSS length (`"45rem"`).',
        },
    )
