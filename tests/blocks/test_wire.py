"""BlockEditor: the change event (only what changed), the merge with the document and `on_blocks`."""

import json
import time

import pytest

from ardor import App, Block, BlockChange, BlockEditor, State
from ardor.components.blocks.blocks import MAX_BLOCKS
from ardor.testing import Tester

DOC = (
    Block("a", "h1", "Title"),
    Block("b", "paragraph", "one"),
    Block("c", "todo", "two", checked=True),
    Block("t", "toggle", "More", open=True),
    Block("k", "paragraph", "inside", parent="t"),
)


class Doc(State):
    doc: tuple[Block, ...] = DOC
    seen: tuple[tuple[BlockChange, ...], ...] = ()

    def got(self, blocks: tuple[Block, ...]) -> None:
        self.doc = blocks

    def per_block(self, changes: list[BlockChange]) -> None:
        self.seen = (*self.seen, tuple(changes))


def make(**handlers) -> Tester:
    return Tester(App(Doc(), lambda s: (yield BlockEditor(s.doc, key="ed", **handlers))))


def send(t: Tester, order, blocks) -> None:
    """What the page does: the same event to each handler the editor has, `blocks` before `change`."""
    for name in ("blocks", "change"):
        if name in t.find("ed").events:
            t.send("ed", name, {"order": order, "blocks": blocks})


def test_a_changed_field_updates_only_that_block():
    t = make(on_change=Doc.got)
    send(t, None, [{"id": "b", "text": "one!"}])
    assert t.state.doc[1] == Block("b", "paragraph", "one!")
    assert t.state.doc[2:] == DOC[2:]


def test_order_moves_blocks_and_a_new_block_comes_whole():
    t = make(on_change=Doc.got)
    send(t, ["b", "a", "n", "c", "t", "k"], [{"id": "n", "type": "bullet", "text": "new", "indent": 1}])
    assert [b.id for b in t.state.doc] == ["b", "a", "n", "c", "t", "k"]
    assert t.state.doc[2] == Block("n", "bullet", "new", indent=1)


def test_a_field_set_back_to_its_default_is_applied():
    t = make(on_change=Doc.got)
    send(t, None, [{"id": "c", "checked": False}])
    assert t.state.doc[2].checked is False


def test_the_whole_document_as_a_list_is_still_accepted():
    t = make(on_change=Doc.got)
    t.send("ed", "change", [{"id": "z", "type": "paragraph", "text": "only"}])
    assert t.state.doc == (Block("z", "paragraph", "only"),)


@pytest.mark.parametrize(
    "bad",
    [
        {"order": None},
        {"order": None, "blocks": "x"},
        {"order": None, "blocks": [{"text": "no id"}]},
        {"order": None, "blocks": [{"id": "b", "extra": 1}]},
        {"order": None, "blocks": [{"id": "b", "type": "nope"}]},
        {"order": None, "blocks": [{"id": "b"}, {"id": "b"}]},
        {"order": None, "blocks": [{"id": "new", "type": "paragraph"}]},  # new, but `order` does not say where
        {"order": ["a", "a"], "blocks": []},
        {"order": ["a", "ghost"], "blocks": []},  # an id neither side has
        {"order": ["a"], "blocks": [{"id": "b", "text": "x"}]},  # a sent block that `order` leaves out
        {"order": [1, 2], "blocks": []},
        {"order": "abc", "blocks": []},
        {"order": ["a", "k"], "blocks": []},  # `k` needs its parent `t`
        {"order": None, "blocks": [{"id": "b", "text": "x" * 30_000}]},
        {"order": [f"i{n}" for n in range(MAX_BLOCKS + 1)], "blocks": []},
    ],
)
def test_a_change_that_is_not_valid_leaves_the_document_as_it_was(bad):
    t = make(on_change=Doc.got)
    t.send("ed", "change", bad)
    assert t.state.doc == DOC


def test_on_blocks_gets_one_change_for_each_block_that_moved_changed_came_or_went():
    t = make(on_change=Doc.got, on_blocks=Doc.per_block)
    send(t, ["b", "n", "a", "c", "t"], [{"id": "n", "type": "paragraph", "text": "new"}, {"id": "c", "text": "2"}])
    (changes,) = t.state.seen
    assert [(c.kind, c.id) for c in changes] == [("remove", "k"), ("add", "n"), ("update", "c"), ("move", "b")]
    assert changes[1].block == Block("n", "paragraph", "new")
    assert changes[1].index == 1
    assert changes[0].block is None
    assert [b.id for b in t.state.doc] == ["b", "n", "a", "c", "t"]


def test_typing_does_not_tell_on_blocks_about_other_blocks():
    t = make(on_change=Doc.got, on_blocks=Doc.per_block)
    send(t, None, [{"id": "b", "text": "one!"}])
    (changes,) = t.state.seen
    assert [(c.kind, c.id) for c in changes] == [("update", "b")]


def test_on_blocks_alone_still_sees_the_change_and_readonly_has_no_events():
    t = make(on_blocks=Doc.per_block)
    send(t, None, [{"id": "b", "text": "x"}])
    assert len(t.state.seen) == 1
    ro = make(on_change=Doc.got, on_blocks=Doc.per_block, readonly=True)
    assert not set(ro.find("ed").to_json().get("on", [])) & {"change", "blocks"}


def test_typing_in_a_big_document_sends_a_small_event_and_python_merges_it_fast():
    big = tuple(Block(f"b{n}", "paragraph", f"line number {n} with some words") for n in range(MAX_BLOCKS))

    class Big(State):
        doc: tuple[Block, ...] = big

        def got(self, blocks: tuple[Block, ...]) -> None:
            self.doc = blocks

    t = Tester(App(Big(), lambda s: (yield BlockEditor(s.doc, on_change=Big.got, key="ed"))))
    event = {"order": None, "blocks": [{"id": "b1000", "text": "line number 1000 with some words!"}]}
    whole = [{"id": b.id, "type": b.type, "text": b.text} for b in big]
    assert len(json.dumps(event)) < 100
    assert len(json.dumps(event)) * 100 < len(json.dumps(whole))
    start = time.perf_counter()
    t.send("ed", "change", event)
    elapsed = time.perf_counter() - start
    assert t.state.doc[1000].text.endswith("words!")
    assert elapsed < 0.5
