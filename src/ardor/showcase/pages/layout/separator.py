"""The Separator page."""

from __future__ import annotations

from ardor import Button, Column, Input, Row, Separator, Text

from ...components import demo, page
from ...registry import docs


def separator_basic():
    with Column(gap=3, width="100%"):
        yield Text("Sign in to your account", weight="semibold")
        yield Separator()
        yield Text("Use your email and password.", muted=True, size="sm")


def separator_label():
    with Column(gap=3, width="100%"):
        yield Button("Continue with Google", variant="outline", icon="globe")
        yield Separator("or")
        yield Input("", placeholder="name@example.com")


def separator_vertical():
    with Row(gap=3, align="center"):
        yield Text("Blog", weight="semibold")
        yield Separator(orientation="vertical")
        yield Text("Docs")
        yield Separator(orientation="vertical")
        yield Text("Source")


@docs("layout", "Separator")
def separator_page(s):
    yield page(
        "Separator",
        "A line that separates blocks of content, with an optional label in the middle.",
        demo(separator_basic, "Default", width=22),
        demo(separator_label, "With label", "The text passed becomes the label in the center of the line.", width=22),
        demo(separator_vertical, "Vertical", 'In a `Row`, `orientation="vertical"` takes the height of the row.'),
        props={
            "label": "Text in the middle of the line.",
            "orientation": "`horizontal` (default) or `vertical`; the label applies only when horizontal.",
        },
    )
