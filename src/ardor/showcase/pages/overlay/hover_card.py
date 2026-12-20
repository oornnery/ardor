"""The HoverCard page."""

from __future__ import annotations

from ardor import Avatar, Button, Column, HoverCard, Row, Text

from ...components import demo, page
from ...registry import docs


def hovercard_basic(s):
    with HoverCard(Button("@ardor", variant="link")):
        yield Row(
            Avatar(name="Ardor UI"),
            Column(
                Text("@ardor", weight="medium"),
                Text("Desktop UI in Python, with the look of shadcn/ui.", muted=True, size="sm"),
                Text("Created in 2026", muted=True, size="xs"),
                gap=1,
            ),
            gap=3,
        )


def hovercard_text(s):
    with Row(gap=1, align="center"):
        yield Text("Reviewed by", muted=True)
        with HoverCard(Button("Ann Smith", variant="link", size="sm"), open_delay=0.2):
            yield Text("Ann Smith", weight="medium")
            yield Text("Engineering · Boston", muted=True, size="sm")


@docs("overlay", "HoverCard")
def hover_card(s):
    yield page(
        "HoverCard",
        "A preview card on mouse hover: it disappears on leave and makes no round trip to Python.",
        demo(hovercard_basic, "Default", "The first argument is the trigger; the `with` block fills the card."),
        demo(hovercard_text, "Short delay", "`open_delay` and `close_delay` are in seconds."),
        props={
            "trigger": "The component the mouse must touch.",
            "open_delay": "Seconds to wait before opening.",
            "close_delay": "Seconds to wait before closing.",
        },
    )
