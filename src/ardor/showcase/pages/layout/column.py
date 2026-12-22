"""The Column page."""

from __future__ import annotations

from ardor import Avatar, Badge, Button, Column, Input, Row, Text

from ...components import demo, page
from ...registry import docs
from .state import LayoutState


def column_basic(s):
    with Column(gap=2):
        yield Text("Sign in", weight="semibold", size="lg")
        yield Input(s.layout.email, placeholder="Email", on_submit=LayoutState.sign_in)
        yield Input("", placeholder="Password", type="password", on_submit=LayoutState.sign_in)
        yield Button("Continue", variant="primary", on_click=LayoutState.sign_in)


def column_align():
    with Column(gap=1, align="center"):
        yield Avatar(name="Cara Dunn")
        yield Text("Cara Dunn", weight="medium")
        yield Text("Data engineer", muted=True, size="sm")


def column_gap():
    with Row(gap=8, align="start"):
        with Column(gap=1):
            yield Badge("gap=1", tone="outline")
            yield Badge("Draft", tone="secondary")
            yield Badge("Review", tone="secondary")
        with Column(gap=4):
            yield Badge("gap=4", tone="outline")
            yield Badge("Draft", tone="secondary")
            yield Badge("Review", tone="secondary")


def column_max_width():
    with Column(gap=2, align="center", width="100%"), Column(gap=1, max_width=280):
        yield Text("max_width=280", weight="medium")
        yield Text("It stops growing at 280 px and the parent centers it.", muted=True, size="sm")


@docs("layout", "Column")
def column_page(s):
    yield page(
        "Column",
        "Children stacked, one per line. The most used container in the lib.",
        demo(column_basic, "Default", width=18),
        demo(column_align, "Center", '`align="center"` centers the children horizontally.'),
        demo(column_gap, "Spacing", "`gap` controls the distance between children."),
        demo(column_max_width, "Maximum width", 'In a parent with `align="center"` the capped column is centered.'),
        props={
            "gap": "Space between children: a number on the scale (4 = 1rem) or CSS.",
            "align": "Horizontal alignment of the children: `start`, `center`, `end`, `stretch`.",
            "justify": "Vertical distribution, when the column has its own height.",
            "grow": "Takes the free space of the parent.",
            "pad": "Inner padding, on the same scale as `gap`.",
            "width": 'Width: a number on the scale or CSS (`"100%"`).',
            "max_width": 'The most it grows: px (a number) or a CSS length (`"45rem"`).',
        },
    )
