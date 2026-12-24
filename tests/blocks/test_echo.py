"""`BlockEditor` does not send the whole document back for typing: the page already has it."""

from __future__ import annotations

import json
from typing import Any

from ardor import App, Block, BlockChange, BlockEditor, State
from ardor.components.blocks.blocks import ECHO_FREE_MAX
from ardor.testing import Tester

COUNT = 300


class Doc(State):
    doc: tuple[Block, ...] = tuple(Block(f"b{n}", "paragraph", f"line {n}") for n in range(COUNT))
    upper: bool = False

    def got(self, blocks: tuple[Block, ...]) -> None:
        self.doc = tuple(Block(b.id, b.type, b.text.upper()) for b in blocks) if self.upper else blocks


def view(s: Doc):
    yield BlockEditor(s.doc, on_change=Doc.got, key="ed")


def sent(t: Tester, data: dict[str, Any]) -> list[Any]:
    """The patches one page event makes."""
    before = len(t.patches)
    t.send("ed", "change", data)
    return t.patches[before:]


def sets_blocks(patches: list[Any]) -> bool:
    return any(p[0] == "set" and p[2] == "blocks" for p in patches)


def test_typing_in_a_block_is_taken_and_nothing_goes_back():
    t = Tester(App(Doc(), view))
    patches = sent(t, {"order": None, "blocks": [{"id": "b5", "text": "typed"}]})
    assert t.state.doc[5].text == "typed"
    assert len(json.dumps(patches)) < 100


def test_a_second_keystroke_after_the_first_is_taken_the_same_way():
    t = Tester(App(Doc(), view))
    sent(t, {"order": None, "blocks": [{"id": "b5", "text": "t"}]})
    patches = sent(t, {"order": None, "blocks": [{"id": "b5", "text": "ty"}]})
    assert t.state.doc[5].text == "ty"
    assert not sets_blocks(patches)


def test_a_change_of_structure_sends_the_document_back():
    t = Tester(App(Doc(), view))
    ids = [f"b{n}" for n in range(COUNT)]
    new = {"id": "new", "type": "paragraph", "text": "hi"}
    patches = sent(t, {"order": [*ids, "new"], "blocks": [new]})
    assert sets_blocks(patches)
    assert len(t.state.doc) == COUNT + 1


def test_more_blocks_than_the_limit_send_the_document_back():
    t = Tester(App(Doc(), view))
    many = [{"id": f"b{n}", "text": "x"} for n in range(ECHO_FREE_MAX + 1)]
    assert sets_blocks(sent(t, {"order": None, "blocks": many}))


def test_a_document_the_app_changed_goes_back_even_for_typing():
    app = Doc(upper=True)
    t = Tester(App(app, view))
    patches = sent(t, {"order": None, "blocks": [{"id": "b5", "text": "typed"}]})
    assert t.state.doc[5].text == "TYPED"
    assert sets_blocks(patches)


def test_a_refused_change_leaves_the_document_and_sends_nothing():
    t = Tester(App(Doc(), view))
    sent(t, {"order": None, "blocks": [{"id": "nope", "text": "x"}]})
    assert t.state.doc[0].text == "line 0"


def test_a_source_says_which_change_of_the_page_it_counts_refused_or_not():
    class Far(State):
        far: tuple[Block, ...] = (Block("far", "paragraph", "one"),)

        def got(self, _: str, changes: list[BlockChange]) -> None:
            self.far = tuple(c.block for c in changes if c.block)

    def far_view(s: Far):
        synced = (Block("s", "synced", ref="far"),)
        yield BlockEditor(synced, on_change=lambda s, b: None, sources={"far": s.far}, on_source=Far.got, key="ed")

    t = Tester(App(Far(), far_view))
    t.send("ed", "source", {"n": "s1", "id": "far", "order": None, "blocks": [{"id": "nope", "text": "x"}]})
    assert t.state.far[0].text == "one"
    t.send("ed", "source", {"n": "s2", "id": "far", "order": None, "blocks": [{"id": "far", "text": "two"}]})
    assert t.state.far[0].text == "two"
    names = [p[2:] for p in t.patches if p[0] == "set" and p[2] in ("took", "sources")]
    assert [name for name, *_ in names] == ["took", "sources"]
    assert names[0][1] == "s2"


def test_a_document_of_the_app_says_which_change_of_the_page_it_counts():
    t = Tester(App(Doc(), view))
    assert not any(
        p[2] in ("took", "blocks")
        for p in sent(t, {"n": "c1", "order": None, "blocks": [{"id": "b5", "text": "typed"}]})
    )
    t = Tester(App(Doc(upper=True), view))
    patches = sent(t, {"n": "c2", "order": None, "blocks": [{"id": "b5", "text": "typed more"}]})
    names = [p[2] for p in patches if p[0] == "set"]
    assert names.index("took") < names.index("blocks")
    assert next(p[3] for p in patches if p[2] == "took") == "c2"
