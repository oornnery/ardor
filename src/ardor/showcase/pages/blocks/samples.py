"""Sample data of the blocks pages."""

from __future__ import annotations

from ardor import Block

from ...data.media import PHOTO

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

PAGES = (
    ("roadmap", "Roadmap Q3", "file-text"),
    ("meeting-notes", "Meeting notes"),
    ("ideas", "Ideas"),
    ("retro", "Retro"),
)
PEOPLE = (("ana", "Ana Souza, design"), ("bruno", "Bruno Lima, backend"), ("carla", "Carla Reis, product"))
TITLES = {pid: (rest[0] if rest else pid) for pid, *rest in PAGES}

NOTES = (
    Block("n1", "h1", "Weekly sync"),
    Block(
        "n2", "paragraph", "Talk to [@ana](mention:ana) about the [Roadmap Q3](page:roadmap): **two items** slipped."
    ),
    Block("n3", "paragraph", "Select text to *format* it: ~~old plan~~, [new date](color:success) and `code`."),
    Block("n4", "toggle", "Agenda", open=True),
    Block("n5", "todo", "Review the [Roadmap Q3](page:roadmap) draft", parent="n4"),
    Block("n6", "todo", "Plan the [retro](page:retro)", checked=True, parent="n4"),
    Block("n7", "h2", "Status"),
    Block(
        "n8",
        "table",
        rows=(("Area", "Owner", "State"), ("Design", "Ana", "Done"), ("Backend", "Bruno", "Late")),
        header=True,
    ),
    Block("n9", "image", "A caption goes here", src=PHOTO, width=50),
    Block("n10", "h2", "Two views"),
    Block("n11", "columns"),
    Block("n12", "paragraph", "Left column: what shipped.", parent="n11", col=0),
    Block("n13", "paragraph", "Right column: what is next, see [Ideas](page:ideas).", parent="n11", col=1),
)
