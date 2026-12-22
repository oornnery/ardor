"""BlockEditor: the page's undo may bring back what the page took out, and nothing else only the app can add."""

from ardor import App, Block, BlockEditor, Button, State, Text
from ardor.components.blocks.wire import Removed, block_json
from ardor.testing import Tester

DOC = (
    Block("a", "paragraph", "before"),
    Block("c1", "view"),
    Block("f", "file", name="report.xlsx", src="/data/report.xlsx"),
    Block("s", "synced", ref="a"),
)
SECRET = Block("x", "file", name="secret", src="/data/secret")


class Doc(State):
    doc: tuple[Block, ...] = DOC
    turn: int = 0

    def got(self, blocks: tuple[Block, ...]) -> None:
        self.doc = blocks

    def next_turn(self) -> None:
        self.turn += 1

    def cut(self) -> None:
        self.doc = (DOC[0],)


def editor(s: Doc):
    views = [Text("chart", key=b.id) for b in s.doc if b.type == "view"]
    yield BlockEditor(s.doc, *views, on_change=Doc.got, placeholder=f"Write {s.turn}", key="ed")
    yield Button("Turn", on_click=Doc.next_turn, key="turn")
    yield Button("Cut", on_click=Doc.cut, key="cut")


def change(t: Tester, *blocks: Block) -> None:
    """The page's document becomes `blocks`."""
    held = {b.id: b for b in t.state.doc}
    new = [block_json(b) for b in blocks if held.get(b.id) != b]
    t.send("ed", "change", {"order": [b.id for b in blocks], "blocks": new})


def test_the_page_brings_back_the_view_the_file_and_the_synced_copy_it_removed():
    t = Tester(App(Doc(), editor))
    change(t, DOC[0])
    assert not t.find("ed").children
    change(t, *DOC)
    assert t.state.doc == DOC
    assert [c.key for c in t.find("ed").children] == ["c1"]


def test_a_source_and_its_copy_removed_together_come_back_together():
    t = Tester(App(Doc(), editor))
    change(t, DOC[1])
    change(t, *DOC)
    assert t.state.doc == DOC


def test_it_still_can_after_other_edits_and_other_renders():
    t = Tester(App(Doc(), editor))
    change(t, DOC[0])
    t.click("turn")
    change(t, DOC[0], Block("n", "paragraph", "new"))
    change(t, *DOC)
    assert t.state.doc == DOC


def test_a_local_file_the_document_never_held_is_refused_after_a_removal_too():
    t = Tester(App(Doc(), editor))
    change(t, DOC[0])
    change(t, DOC[0], SECRET)
    assert t.state.doc == (DOC[0],)


def test_what_the_app_took_out_does_not_come_back():
    t = Tester(App(Doc(doc=(*DOC, SECRET)), editor))
    change(t, DOC[0], SECRET)
    t.click("cut")
    for lost in (DOC[1], DOC[2], SECRET):
        change(t, DOC[0], lost)
        assert t.state.doc == (DOC[0],)


def test_only_what_the_page_cannot_add_is_remembered():
    web = "https://example.com/a"
    removed = Removed((*DOC, Block("w", "pdf", src=f"{web}.pdf"), Block("i", "image", src=f"{web}.png")))
    removed.take(())
    assert set(removed.blocks) == {"c1", "f", "s"}
