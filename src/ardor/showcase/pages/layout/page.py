"""The Page page."""

from __future__ import annotations

from ardor import Card, Heading, Page, Text

from ...components import FRAME, demo, page
from ...registry import docs

PAGE_FRAME = {**FRAME, "overflow": "auto"}  # the Page scrolls by itself


def page_basic():
    with Page(height=56, width="100%", css=PAGE_FRAME):
        yield Heading("Monthly report", level=3)
        for week in range(1, 7):
            yield Card(Text(f"{week * 38} orders closed", muted=True), title=f"Week {week}")


def page_pad():
    with Page(height=28, width="100%", css=PAGE_FRAME, pad=2, gap=2):
        yield Text("Tight padding: pad=2", weight="medium")
        yield Text("Useful in narrow panels or dense lists.", muted=True, size="sm")


@docs("layout", "Page")
def page_page(s):
    yield page(
        "Page",
        "The main area of the app: takes the remaining space and scrolls by itself when the content is larger.",
        demo(
            page_basic,
            "With scrolling",
            "Scroll the content: only the `Page` scrolls, the rest of the window stays still.",
            width=34,
        ),
        demo(page_pad, "Padding", "`pad` (default 6 = 1.5rem) and `gap` adjust the spacing.", width=34),
        props={
            "pad": "Inner padding (default 6 = 1.5rem).",
            "gap": "Space between children (default 4 = 1rem).",
        },
    )
