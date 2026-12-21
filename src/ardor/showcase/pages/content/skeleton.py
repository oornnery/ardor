"""The Skeleton page."""

from __future__ import annotations

from ardor import Avatar, Button, Column, Row, Skeleton, Text

from ...components import demo, page
from ...data.media import AVATAR
from ...registry import docs
from .state import ContentState


def skeleton_card():
    with Row(gap=3):
        yield Skeleton(width=12, height=12, css={"border-radius": "9999px"})
        with Column(gap=2):
            yield Skeleton(width=48, height=4)
            yield Skeleton(width=32, height=4)


def skeleton_load(s):
    yield Button("Load profile", variant="outline", loading=s.content.loading, on_click=ContentState.load)
    if s.content.loaded:
        with Row(gap=3):
            yield Avatar(src=AVATAR, name="Ann Smith")
            with Column(gap=0):
                yield Text("Ann Smith", weight="medium")
                yield Text("ann@example.com", muted=True, size="sm")
    else:
        with Row(gap=3):
            yield Skeleton(width=10, height=10, css={"border-radius": "9999px"})
            with Column(gap=2):
                yield Skeleton(width=32, height=4)
                yield Skeleton(width=44, height=4)


def skeleton_blocks():
    with Column(gap=2, width="100%"):
        yield Skeleton(height=32)
        yield Skeleton(height=4)
        yield Skeleton(width="60%", height=4)


@docs("content", "Skeleton")
def skeleton_page(s):
    yield page(
        "Skeleton",
        "A pulsing block that holds the place of the content while it loads.",
        demo(skeleton_load, "Default", "The `async` handler swaps the skeleton for the content when it finishes."),
        demo(skeleton_card, "Profile", "`width` and `height` use the scale (4 = 1rem); round it with `css`."),
        demo(skeleton_blocks, "Card", "Without `width` it fills the whole row.", width=22),
        props={
            "width": "Width: a scale number or CSS.",
            "height": "Height: a scale number or CSS.",
        },
    )
