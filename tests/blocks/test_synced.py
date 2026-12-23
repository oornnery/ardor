"""BlockEditor: synced blocks (a copy that edits its source), sources from other documents and their Markdown."""

import pytest

from ardor import App, Block, BlockChange, BlockEditor, State, blocks_to_markdown
from ardor.components.blocks.wire import merge, source_cleaner
from ardor.testing import Tester

DOC = (
    Block("a", "paragraph", "source"),
    Block("t", "toggle", "Rules", open=True),
    Block("k", "bullet", "inside", parent="t"),
    Block("s", "synced", ref="t"),
    Block("p", "paragraph", "plain"),
)
OTHER = (Block("x", "toggle", "Shared", open=True), Block("y", "paragraph", "far away", parent="x"))


class Doc(State):
    doc: tuple[Block, ...] = DOC
    seen: tuple[tuple[BlockChange, ...], ...] = ()
    from_source: tuple[tuple[str, tuple[BlockChange, ...]], ...] = ()

    def got(self, blocks: tuple[Block, ...]) -> None:
        self.doc = blocks

    def per_block(self, changes: list[BlockChange]) -> None:
        self.seen = (*self.seen, tuple(changes))

    def source(self, source_id: str, changes: list[BlockChange]) -> None:
        self.from_source = (*self.from_source, (source_id, tuple(changes)))


def make(**props) -> Tester:
    return Tester(App(Doc(), lambda s: (yield BlockEditor(s.doc, key="ed", **props))))


def test_a_synced_block_needs_a_ref_that_is_not_itself():
    with pytest.raises(ValueError, match="`ref`"):
        Block("s", "synced")
    with pytest.raises(ValueError, match="itself"):
        Block("s", "synced", ref="s")
    with pytest.raises(ValueError, match="only applies to synced"):
        Block("s", "paragraph", ref="a")


def test_a_synced_block_has_no_text_of_its_own():
    with pytest.raises(ValueError, match="no `text`"):
        Block("s", "synced", "hello", ref="a")


def test_a_synced_block_cannot_point_at_another_synced_block():
    doc = (*DOC, Block("s2", "synced", ref="s"))
    with pytest.raises(ValueError, match="no chains"):
        BlockEditor(doc)


def test_a_synced_block_cannot_point_at_its_ancestor():
    doc = (Block("t", "toggle", "Rules"), Block("s", "synced", ref="t", parent="t"))
    with pytest.raises(ValueError, match="ancestors"):
        BlockEditor(doc)


def test_a_source_that_holds_a_synced_block_is_refused():
    doc = (
        Block("a", "paragraph", "x"),
        Block("s", "synced", ref="a"),
        Block("t", "toggle"),
        Block("z", "synced", ref="a", parent="t"),
    )
    with pytest.raises(ValueError, match="no chains"):
        BlockEditor((*doc, Block("u", "synced", ref="t")))


def test_a_synced_block_whose_source_is_gone_is_valid():
    BlockEditor((Block("s", "synced", ref="gone"),))


def test_the_page_edits_the_source_through_the_copy_and_on_blocks_reports_the_source():
    t = make(on_change=Doc.got, on_blocks=Doc.per_block)
    t.send("ed", "blocks", {"order": None, "blocks": [{"id": "k", "text": "edited in the copy"}]})
    t.send("ed", "change", {"order": None, "blocks": [{"id": "k", "text": "edited in the copy"}]})
    assert [c.kind for c in t.state.seen[0]] == ["update"]
    assert t.state.seen[0][0].id == "k"
    assert t.state.doc[2].text == "edited in the copy"
    assert t.state.doc[3] == DOC[3]


def test_the_page_makes_a_synced_block_from_a_block_the_document_holds():
    t = make(on_change=Doc.got)
    new = {"id": "n", "type": "synced", "ref": "a"}
    t.send("ed", "change", {"order": ["a", "t", "k", "s", "p", "n"], "blocks": [new]})
    assert t.state.doc[-1] == Block("n", "synced", ref="a")


def test_the_page_cannot_point_a_synced_block_at_something_python_does_not_hold():
    new = {"order": [*(b.id for b in DOC), "m"], "blocks": [{"id": "m", "type": "synced", "ref": "nope"}]}
    with pytest.raises(ValueError, match="not a block this document holds"):
        merge(DOC, new)


def test_the_page_may_add_a_source_and_its_copy_together():
    both = [{"id": "n", "type": "paragraph", "text": "new"}, {"id": "m", "type": "synced", "ref": "n"}]
    new = merge(DOC, {"order": [*(b.id for b in DOC), "n", "m"], "blocks": both})
    assert new[-1] == Block("m", "synced", ref="n")


def test_the_page_may_point_a_synced_block_at_a_source_of_another_document():
    new = {"order": [*(b.id for b in DOC), "m"], "blocks": [{"id": "m", "type": "synced", "ref": "x"}]}
    assert merge(DOC, new, {"x"})[-1] == Block("m", "synced", ref="x")


def test_deleting_the_source_leaves_its_copies_as_a_placeholder():
    t = make(on_change=Doc.got)
    t.send("ed", "change", {"order": ["a", "s", "p"], "blocks": []})
    assert [b.id for b in t.state.doc] == ["a", "s", "p"]
    assert t.state.doc[1].ref == "t"


def test_sources_are_checked_when_the_editor_is_built():
    with pytest.raises(ValueError, match="top block"):
        BlockEditor(DOC, sources={"x": [Block("w", "paragraph")]})
    with pytest.raises(ValueError, match="not in the document"):
        BlockEditor(DOC, sources={"a": [Block("a", "paragraph")]})
    with pytest.raises(ValueError, match="no synced"):
        BlockEditor(DOC, sources={"x": [Block("x", "paragraph"), Block("q", "synced", ref="x", parent="")]})


def test_an_edit_of_a_source_goes_to_on_source_and_not_to_the_document():
    doc = (*DOC, Block("c", "synced", ref="x"))
    t = Tester(
        App(Doc(doc=doc), lambda s: (yield BlockEditor(s.doc, key="ed", sources={"x": OTHER}, on_source=Doc.source)))
    )
    t.send("ed", "source", {"id": "x", "order": None, "blocks": [{"id": "y", "text": "changed"}]})
    ((source_id, changes),) = t.state.from_source
    assert source_id == "x"
    assert [(c.kind, c.id, c.block and c.block.text) for c in changes] == [("update", "y", "changed")]
    assert t.state.doc == doc


@pytest.mark.parametrize(
    "data",
    [
        {"id": "nope", "order": None, "blocks": []},
        {"id": "x", "order": ["x"], "blocks": []},
        {"id": "x", "order": None, "blocks": [{"id": "new", "type": "paragraph", "parent": "x"}]},
        {"id": "x", "order": None, "blocks": [{"id": "y", "type": "synced", "ref": "x"}]},
    ],
)
def test_a_source_edit_that_adds_moves_or_names_an_unknown_source_is_refused(data):
    with pytest.raises(ValueError, match=r"source|synced|order|not"):
        source_cleaner({"x": OTHER})(data)


def test_markdown_writes_the_source_content_at_each_place():
    assert blocks_to_markdown(DOC) == (
        "source\n\n<details open>\n<summary>Rules</summary>\n\n- inside\n\n</details>\n\n"
        "<details open>\n<summary>Rules</summary>\n\n- inside\n\n</details>\n\nplain"
    )


def test_markdown_takes_a_synced_source_from_other_documents_and_skips_a_missing_one():
    doc = (Block("c", "synced", ref="x"), Block("d", "synced", ref="gone"), Block("e", "paragraph", "end"))
    assert (
        blocks_to_markdown(doc, {"x": OTHER})
        == "<details open>\n<summary>Shared</summary>\n\nfar away\n\n</details>\n\nend"
    )
