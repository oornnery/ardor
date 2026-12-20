"""BlockEditor: a block-based text editor."""

from __future__ import annotations

from ardor import (
    Badge,
    Block,
    BlockEditor,
    Button,
    Code,
    Row,
    State,
    Text,
    blocks_to_markdown,
)

from ..kit import demo, page
from ..registry import docs

DOC = (
    Block("t", "h1", "Sprint notes"),
    Block(
        "p",
        "paragraph",
        "Write in **blocks**: *italic*, `code` and [links](https://example.com) fit in each line.",
    ),
    Block("c", "callout", "Type / in an empty block to pick the type, or use # , - , 1. , [] , > and ---."),
    Block("h", "h2", "To do"),
    Block("k1", "todo", "Review the type menu", checked=True),
    Block("k2", "todo", "Drag a block by the handle on the left"),
    Block("l1", "bullet", "List items"),
    Block("l2", "bullet", "Tab indents, Shift+Tab outdents", indent=1),
    Block("q", "quote", "Whoever writes in blocks never loses their place."),
    Block("x", "code", 'def hello(name):\n    return f"Hello, {name}"', language="python"),
    Block("d", "divider"),
    Block("e", "paragraph", "The end."),
)
SMALL = (Block("a", "paragraph", "Read only: nothing here changes."), Block("b", "bullet", "Item"))


class BlocksState(State):
    doc: tuple[Block, ...] = DOC
    markdown: str = ""
    changes: int = 0

    def edited(self, blocks: tuple[Block, ...]) -> None:
        self.doc = blocks
        self.changes += 1

    def export(self) -> None:
        self.markdown = blocks_to_markdown(self.doc)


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
            blocks_bound,
            "Bound to a field",
            "`BlockEditor(BlocksState.doc)` writes by itself: both views share the text.",
        ),
        demo(blocks_readonly, "Read only", "`readonly=True` shows the blocks without editing."),
        props={
            "blocks": "Tuple of `Block(id, type, text, checked, language, indent)` (a state field or a value).",
            "on_change": "Handler `(state, blocks)`; Python validates types, ids, sizes and links.",
            "placeholder": "Text of the empty paragraph block.",
            "readonly": "Display only; no handles, menu or editing.",
        },
        also=("Block", "blocks_to_markdown", "markdown_to_blocks"),
    )
