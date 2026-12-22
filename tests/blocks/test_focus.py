"""BlockEditor: focus on one block with its children (`root`, `on_root`)."""

from typing import Any, cast

import pytest

from ardor import App, Block, BlockEditor, State
from ardor.testing import Tester

DOC = (
    Block("a", "h1", "Title"),
    Block("t", "toggle", "Outer", open=True),
    Block("k", "paragraph", "inside", parent="t"),
    Block("u", "toggle", "Inner", open=True, parent="t"),
    Block("w", "paragraph", "deep", parent="u"),
    Block("z", "paragraph", "after"),
)


class Doc(State):
    doc: tuple[Block, ...] = DOC
    root: str | None = None
    moves: int = 0

    def focus(self, block_id: str | None) -> None:
        self.root = block_id
        self.moves += 1


def make(root: str | None = None) -> Tester:
    return Tester(App(Doc(), lambda s: (yield BlockEditor(s.doc, root=root or s.root, on_root=Doc.focus, key="ed"))))


def test_root_goes_to_the_page_when_it_is_a_toggle_or_columns_block():
    assert make("t").find("ed").props["root"] == "t"
    assert make("u").find("ed").props["root"] == "u"


@pytest.mark.parametrize("unknown", ["nothing", "a", "k"])
def test_an_id_that_is_not_a_container_of_the_document_shows_everything(unknown):
    assert "root" not in make(unknown).find("ed").props


def test_root_must_be_a_text_or_none():
    with pytest.raises(ValueError, match="id of a block"):
        BlockEditor(DOC, root=cast(Any, 5))


def test_on_root_gets_the_id_and_none_to_come_back():
    t = make()
    t.send("ed", "root", "t")
    assert t.state.root == "t"
    t.send("ed", "root", None)
    assert t.state.root is None
    assert t.state.moves == 2


@pytest.mark.parametrize("bad", ["ghost", "k", "a", 3, ["t"], ""])
def test_on_root_refuses_what_is_not_a_container_of_the_document(bad):
    t = make()
    t.send("ed", "root", bad)
    assert (t.state.root, t.state.moves) == (None, 0)
