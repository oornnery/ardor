"""The BlockEditor page."""

from __future__ import annotations

from ardor import Badge, Block, BlockEditor, Button, Code, Column, Row, Text, block_links, block_outline

from ...components import demo, page
from ...registry import docs
from .samples import PEOPLE, TITLES
from .state import BlocksState

SMALL = (Block("a", "paragraph", "Read only: nothing here changes."), Block("b", "bullet", "Item"))


def words(blocks: tuple[Block, ...]) -> int:
    return sum(len(b.text.split()) for b in blocks if b.type != "divider")


def blocks_basic(s):
    with Row(gap=2, align="center"):
        yield Badge(f"{len(s.blocks.doc)} blocks", tone="secondary")
        yield Badge(f"{words(s.blocks.doc)} words", tone="secondary")
        yield Text(f"{s.blocks.changes} edits", muted=True, size="sm")
        yield Button("Export markdown", variant="outline", size="sm", on_click=BlocksState.export)
    yield BlockEditor(s.blocks.doc, on_change=BlocksState.edited, key="editor")
    if s.blocks.markdown:
        yield Code(s.blocks.markdown, lang="markdown")


def blocks_notes(s):
    n = s.blocks
    yield BlockEditor(
        n.notes,
        pages=n.shown_pages,
        mentions=PEOPLE,
        on_change=BlocksState.noted,
        on_page_query=BlocksState.find_page,
        on_open_page=BlocksState.open_page,
        key="notes",
    )
    with Row(gap=6, align="start"):
        with Column(gap=1):
            yield Text("Outline", weight="medium", size="sm")
            for level, title, _ in block_outline(n.notes):
                yield Row(Badge(f"H{level}", tone="secondary"), Text(title, size="sm"), gap=2, align="center")
        with Column(gap=1):
            yield Text("Links to", weight="medium", size="sm")
            with Row(gap=1, wrap=True):
                for page_id in block_links(n.notes):
                    yield Badge(TITLES.get(page_id, page_id), tone="outline")
            yield Text(f"Opened: {n.opened or 'nothing yet'}", muted=True, size="sm")


def blocks_bound(s):
    yield BlockEditor(BlocksState.doc, placeholder="Write here…")


def blocks_readonly(s):
    yield BlockEditor(SMALL, readonly=True)


@docs("blocks", "BlockEditor")
def block_editor(s):
    yield page(
        "BlockEditor",
        "A block-based text editor: each paragraph is a block. Enter creates the next one, Backspace at the start "
        "turns it back into a paragraph and then merges with the one above, the arrows move between blocks, `/` "
        "opens the type menu and the handle on the left drags (or Alt+arrows).",
        demo(
            blocks_basic,
            "Default",
            "`on_change(state, blocks)` gets the new, validated tuple; the count and the markdown come from the state.",
        ),
        demo(
            blocks_notes,
            "Notes page",
            "A toggle, a table, an image and columns, with formatted text, a `[[` page link and an `@` mention: "
            "type `[[` or `@`, select text for the bar, press `/` for the blocks. The outline and the links under "
            "the editor come from `block_outline` and `block_links`; clicking a page link runs `on_open_page`.",
            width=44,
        ),
        demo(
            blocks_bound,
            "Bound to a field",
            "`BlockEditor(BlocksState.doc)` writes by itself: both views share the text.",
        ),
        demo(blocks_readonly, "Read only", "`readonly=True` shows the blocks without editing."),
        props={
            "blocks": "Tuple of `Block` (a state field or a value). Types: text, `h1`-`h3`, lists, `todo`, `quote`, "
            "`code`, `callout`, `divider`, `toggle`, `table`, `image` and `columns`; a toggle or columns holds "
            "blocks through `parent` (and `col`).",
            "on_change": "Handler `(state, blocks)`; Python validates types, ids, sizes and links.",
            "placeholder": "Text of the empty paragraph block.",
            "readonly": "Display only; no handles, menu or editing. Page links still open.",
            "pages": 'What `[[` lists: `"id"`, `(id, title)` or `(id, title, icon)`; the id has no spaces.',
            "mentions": "What `@` lists, in the same shape (`(id, description)`).",
            "on_page_query": "Handler `(state, text)` with what follows `[[`; update `pages` to answer.",
            "on_mention_query": "The same for `@` and `mentions`.",
            "on_open_page": "Handler `(state, page_id)` for a click on a page link; only ids the document links to.",
            "previews": "Maps a page id to the Markdown shown in a card when its link is hovered or focused (the "
            "Backlinks page demo); ids the document does not link to are ignored.",
        },
        also=("Block", "blocks_to_markdown", "markdown_to_blocks", "block_links", "block_outline"),
    )
