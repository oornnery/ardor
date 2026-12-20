"""The Icon page."""

from __future__ import annotations

from ardor import Column, Grid, Icon, Row, Slider, Text

from ...components import demo, page
from ...registry import docs
from .state import ContentState


def icon_sizes(s):
    yield Icon("heart", size=s.content.icon_size)
    yield Slider(ContentState.icon_size, min=12, max=64, label=f"Size: {s.content.icon_size}px")


def icon_gallery():
    names = (
        "house",
        "user",
        "settings",
        "bell",
        "search",
        "mail",
        "calendar",
        "star",
        "trash-2",
        "download",
        "lock",
        "globe",
    )
    with Grid(cols=6, gap=4):
        for name in names:
            with Column(gap=1, align="center"):
                yield Icon(name, size=20)
                yield Text(name, size="xs", muted=True)


def icon_color():
    with Row(gap=3):
        yield Icon("circle-check", size=22, css={"color": "var(--success, #16a34a)"})
        yield Icon("triangle-alert", size=22, css={"color": "#d97706"})
        yield Icon("circle-x", size=22, css={"color": "var(--destructive)"})
        yield Icon("info", size=22, css={"color": "var(--muted-foreground)"})


@docs("content", "Icon")
def icon_page(s):
    yield page(
        "Icon",
        "A Lucide icon by name. A name that does not exist raises an error with similar suggestions.",
        demo(icon_sizes, "Sizes", "`size` is in pixels (default 16).", width=18),
        demo(icon_gallery, "A few names", "There are over a thousand; see them all at lucide.dev.", width=34),
        demo(icon_color, "Color", 'The icon inherits the text color; change it with `css={"color": ...}`.'),
        props={
            "name": 'The Lucide icon name (`"server"`, `"layout-dashboard"`).',
            "size": "Side of the icon, in pixels.",
        },
    )
