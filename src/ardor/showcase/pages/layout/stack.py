"""The Stack page."""

from __future__ import annotations

from ardor import Avatar, Badge, Image, Stack, Text

from ...components import demo, page
from ...data.media import PHOTO
from ...registry import docs


def stack_avatar():
    with Stack(width=12, height=12):
        yield Avatar(name="Ann Smith", css={"width": "3rem", "height": "3rem"})
        yield Badge(
            dot="success", tone="outline", css={"align-self": "end", "justify-self": "end", "padding": "0.15rem"}
        )


def stack_overlay():
    with Stack(width=64, css={"border-radius": "0.5rem", "overflow": "hidden"}):
        yield Image(PHOTO, alt="Mountains at dusk", height=40)
        yield Badge("New", css={"align-self": "start", "justify-self": "start", "margin": "0.5rem"})
        yield Text("Rocky Ridge", weight="medium", css={"align-self": "end", "padding": "0.75rem", "color": "white"})


@docs("layout", "Stack")
def stack_page(s):
    yield page(
        "Stack",
        "Children stacked in the same place, one over another: badges, captions and overlays.",
        demo(stack_avatar, "Corner badge", "Each child positions itself with `align-self` and `justify-self`."),
        demo(stack_overlay, "Caption over image", "The last child stays on top."),
        props={
            "width": "Stack width: a number on the scale or CSS.",
            "height": "Stack height: a number on the scale or CSS.",
            "css": "Extra styles, such as `border-radius` and `overflow`.",
        },
    )
