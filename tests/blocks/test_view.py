"""BlockEditor: a `view` block holds a component of the app, the child of the editor whose key is the block's id."""

from dataclasses import replace

import pytest

from ardor import App, Block, BlockEditor, Button, State, Text, blocks_to_markdown, markdown_to_blocks
from ardor.components.blocks.wire import block_json, merge
from ardor.testing import Tester
from ardor.tree import build

DOC = (
    Block("a", "paragraph", "before"),
    Block("c1", "view"),
    Block("t", "toggle", "More", open=True),
    Block("b", "paragraph", "after"),
)
ORDER = [b.id for b in DOC]
NEW_VIEW = block_json(Block("v2", "view"))


class Doc(State):
    doc: tuple[Block, ...] = DOC
    hits: int = 0

    def got(self, blocks: tuple[Block, ...]) -> None:
        self.doc = blocks

    def hit(self) -> None:
        self.hits += 1


def editor(s: Doc):
    views = [Button(f"Hit {s.hits}", on_click=Doc.hit, key=b.id) for b in s.doc if b.type == "view"]
    yield BlockEditor(s.doc, *views, on_change=Doc.got, key="ed")


def test_a_view_is_a_child_of_the_editor_and_its_events_run():
    t = Tester(App(Doc(), editor))
    assert [c.key for c in t.find("ed").children] == ["c1"]
    t.click("c1")
    assert t.state.hits == 1
    assert t.find("c1").props["text"] == "Hit 1"


def test_a_view_can_be_added_in_a_with_block():
    def view(s: Doc):
        with BlockEditor(s.doc, on_change=Doc.got, key="ed"):
            yield Text("chart", key="c1")

    assert [c.key for c in Tester(App(Doc(), view)).find("ed").children] == ["c1"]


def test_a_view_block_with_no_child_is_empty_and_no_error():
    assert BlockEditor(DOC).children == []


@pytest.mark.parametrize("child", [{}, {"key": "gone"}, {"key": "a"}], ids=["no key", "unknown", "not a view"])
def test_a_child_whose_key_is_not_a_view_block_is_refused(child):
    with pytest.raises(ValueError, match="id of a view block"):
        BlockEditor(DOC, Text("x", **child))


def test_a_child_in_a_with_block_is_checked_too():
    def view(s: Doc):
        with BlockEditor(s.doc, on_change=Doc.got, key="ed"):
            yield Text("chart", key="a")

    with pytest.raises(ValueError, match="id of a view block"):
        build(view, Doc())


def test_a_view_block_has_no_text():
    with pytest.raises(ValueError, match="text"):
        BlockEditor((Block("c1", "view", "words"),))


@pytest.mark.parametrize(
    "change",
    [
        {"order": [*ORDER, "v2"], "blocks": [NEW_VIEW]},
        {"order": ORDER, "blocks": [{"id": "a", "type": "view", "text": ""}]},
        [*(block_json(b) for b in DOC), NEW_VIEW],
    ],
    ids=["a new one", "a paragraph turned into one", "in the whole document"],
)
def test_the_page_cannot_make_a_view(change):
    with pytest.raises(ValueError, match="only the app adds one"):
        merge(DOC, change)


def test_the_page_moves_a_view_into_a_toggle_and_deletes_it():
    inside = block_json(replace(DOC[1], parent="t"))
    moved = merge(DOC, {"order": ["a", "t", "c1", "b"], "blocks": [inside]})
    assert [(b.id, b.type, b.parent) for b in moved][2] == ("c1", "view", "t")
    t = Tester(App(Doc(), editor))
    t.send("ed", "change", {"order": ["a", "t", "b"], "blocks": []})
    assert [b.id for b in t.state.doc] == ["a", "t", "b"]
    assert not t.find("ed").children


def test_markdown_leaves_a_view_out_and_keeps_the_numbers_of_the_list_around_it():
    doc = (Block("1", "number", "one"), Block("c1", "view"), Block("2", "number", "two"))
    assert blocks_to_markdown(doc) == blocks_to_markdown((doc[0], doc[2]))
    assert all(b.type != "view" for b in markdown_to_blocks(blocks_to_markdown(DOC)))


def test_a_view_has_no_synced_copy():
    with pytest.raises(ValueError, match="view"):
        BlockEditor((*DOC, Block("s", "synced", ref="c1")))
    with pytest.raises(ValueError, match="view"):
        BlockEditor((Block("s", "synced", ref="v"),), sources={"v": (Block("v", "view"),)})
