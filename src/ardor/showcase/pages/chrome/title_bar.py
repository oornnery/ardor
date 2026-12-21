"""The TitleBar page."""

from __future__ import annotations

from ardor import Badge, Column, Text, TitleBar

from ...components import demo, page
from ...registry import docs


def titlebar_basic(s):
    with Column(width="100%", css={"border": "1px solid var(--border)", "border-radius": "var(--radius)"}):
        with TitleBar("Notes"):
            yield Badge("draft", tone="outline")
        with Column(pad=6):
            yield Text("Window content.", muted=True, size="sm")


@docs("chrome", "TitleBar")
def titlebar_page(s):
    yield page(
        "TitleBar",
        "The title bar of a frameless window (`App(frameless=True)`): drags the window by the title, "
        "children on the right and the minimize, maximize and close buttons.",
        demo(
            titlebar_basic,
            "Default",
            "This showcase has a frame, so only the bar with the title shows here. "
            "Open the inspector on the `open_window` page to see the buttons.",
            width=30,
        ),
        props={"title": "The text; without it, the window title."},
    )
