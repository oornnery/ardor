"""The Center page."""

from __future__ import annotations

from ardor import Center, Icon, Text

from ...components import demo, page
from ...registry import docs


def center_basic():
    with Center(width=80, height=32, css={"border": "1px dashed var(--border)", "border-radius": "0.5rem"}):
        yield Text("Centered on both axes", muted=True)


def center_loading():
    with Center(width=80, height=32, gap=3):
        yield Icon("cloud-off", size=28)
        yield Text("No connection", weight="medium")


@docs("layout", "Center")
def center_page(s):
    yield page(
        "Center",
        "Centers the children horizontally and vertically inside the space it has.",
        demo(
            center_basic,
            "Default",
            "Give it `width` and `height` (or let the parent do it) so it has something to center in.",
        ),
        demo(center_loading, "Screen state", "Several children stay together, all centered."),
        props={
            "gap": "Space between children.",
            "width": "Width: a number on the scale or CSS.",
            "height": "Height: a number on the scale or CSS.",
            "grow": "Takes the free space of the parent.",
        },
    )
