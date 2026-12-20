"""Sample data of the blocks pages."""

from __future__ import annotations

from ardor import Block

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
