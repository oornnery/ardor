"""The Outline page."""

from __future__ import annotations

from ardor import BlockEditor, Markdown, Outline, Row, Scroll, Text, block_outline, markdown_outline

from ...components import demo, page
from ...registry import docs
from .samples import OUTLINE_MD
from .state import BlocksState

HEIGHT = "22rem"


def outline_markdown(s):
    with Row(gap=6, align="start"):
        yield Outline(
            markdown_outline(OUTLINE_MD), on_select=BlocksState.pick_heading, target="handbook", width="14rem"
        )
        yield Scroll(Markdown(OUTLINE_MD, key="handbook"), height=HEIGHT, grow=True, pad=3)
    yield Text(f"Last picked: {s.blocks.outline_pick or 'nothing yet'}", muted=True, size="sm")


def outline_editor(s):
    with Row(gap=6, align="start"):
        yield Outline(block_outline(s.blocks.guide), target="guide", width="14rem")
        yield Scroll(BlockEditor(BlocksState.guide, key="guide"), height=HEIGHT, grow=True)


@docs("blocks", "Outline")
def outline(s):
    yield page(
        "Outline",
        "A table of contents. A click scrolls the heading into view and, while the page scrolls, the heading at the "
        "top is highlighted (the page does this itself, with no round trip). Items indent by level.",
        demo(
            outline_markdown,
            "Markdown",
            "`markdown_outline(text)` lists the headings `Markdown` gives an id to. A repeated title gets `-2`.",
            width=44,
        ),
        demo(
            outline_editor,
            "BlockEditor",
            "`block_outline(blocks)` lists the headings of the document: edit one and the outline follows.",
            width=44,
        ),
        props={
            "items": "`(level, text, id)` tuples: what `block_outline` and `markdown_outline` return. Level 1 to 6.",
            "active": "The item shown as current before the page is scrolled (an id from `items`).",
            "on_select": "Handler `(state, id)` for a click on an item; only ids from `items`.",
            "target": "The `key=` of the `BlockEditor` or `Markdown` (or of the `Scroll` around it) with the headings.",
            "label": "Accessible name of the `nav`.",
        },
        also=("markdown_outline",),
    )
