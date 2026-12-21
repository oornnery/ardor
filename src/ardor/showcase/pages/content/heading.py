"""The Heading page."""

from __future__ import annotations

from ardor import Column, Heading, Text

from ...components import demo, page
from ...registry import docs


def heading_levels():
    with Column(gap=2):
        yield Heading("Heading level 1", level=1)
        yield Heading("Heading level 2", level=2)
        yield Heading("Heading level 3", level=3)
        yield Heading("Heading level 4", level=4)


def heading_section():
    with Column(gap=1):
        yield Heading("Billing", level=2)
        yield Text("Revenue and expenses for the last 12 months.", muted=True)


@docs("content", "Heading")
def heading_page(s):
    yield page(
        "Heading",
        "A section heading, from `<h1>` to `<h4>`. The level sets the size and the place in the page structure.",
        demo(heading_levels, "Levels", "Use one `level=1` per page and go down without skipping levels."),
        demo(heading_section, "With support text", "A muted `Text` below explains the section."),
        props={
            "text": "The heading text.",
            "level": "From 1 (largest) to 4 (smallest).",
        },
    )
