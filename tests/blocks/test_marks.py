"""BlockEditor: underline and highlight marks, suggestion paths, "Create" row, gutter; NoteHeader inset and title."""

import time

import pytest

from ardor import App, Block, BlockEditor, NoteHeader, State, blocks_to_markdown, markdown_to_blocks
from ardor.components.blocks.inline import check_inline, inline_plain
from ardor.testing import Tester


class Doc(State):
    doc: tuple[Block, ...] = (Block("a", "paragraph", "x"),)
    made: str = ""

    def got(self, blocks: tuple[Block, ...]) -> None:
        self.doc = blocks

    def create(self, title: str) -> tuple[str, str]:
        self.made = title
        return "new-page", title.title()

    def create_nothing(self, title: str) -> None:
        self.made = title

    def create_bad(self, title: str) -> str:
        return "has space"


def editor(**kw):
    return BlockEditor(Doc().doc, key="ed", **kw)


def test_underline_and_highlight_marks_round_trip_through_markdown():
    text = "a <u>under</u> and ==lit== and **<u>both</u>**"
    blocks = (Block("a", "paragraph", text),)
    md = blocks_to_markdown(blocks)
    assert md.strip() == text
    assert markdown_to_blocks(md)[0].text == text


def test_underline_and_highlight_show_no_marks_in_plain_text():
    assert inline_plain("a <u>b</u> ==c== d") == "a b c d"


def test_bold_around_italic_shows_no_marks_in_plain_text():
    assert inline_plain("a ***b c*** d") == "a b c d"
    with pytest.raises(ValueError, match="colour"):
        Block("a", "paragraph", "***[x](color:pink)***")


def test_an_unclosed_or_spaced_mark_stays_plain_text():
    for text in ("<u>open", "a == b == c", "<script>x</script>"):
        check_inline(text)
        assert inline_plain(text) == text


def test_marks_inside_underline_are_still_checked():
    with pytest.raises(ValueError, match="colour"):
        Block("a", "paragraph", "<u>[x](color:pink)</u>")


def test_suggestion_path_goes_to_the_page_and_is_optional():
    ed = editor(pages=[("a", "Alpha", None, "Team/Notes"), ("b", "Beta")])
    pages = ed.props["pages"]
    assert pages[0]["path"] == "Team/Notes"
    assert "path" not in pages[1]
    with pytest.raises(ValueError, match="path"):
        editor(pages=[("a", "Alpha", None, 5)])


def test_create_link_runs_the_handler_with_the_query_and_refuses_blank_text():
    t = Tester(App(Doc(), lambda s: (yield BlockEditor(s.doc, on_change=Doc.got, on_create_link=Doc.create, key="ed"))))
    assert t.find("ed").props["creates_pages"] is True
    t.send("ed", "create_link", "my page")
    assert t.state.made == "my page"
    t.send("ed", "create_link", "   ")
    assert t.state.made == "my page"  # a blank title never reached the handler
    t.close()


def test_create_link_needs_a_key_for_the_page_to_get_the_link_back():
    with pytest.raises(ValueError, match="key"):
        BlockEditor(Doc().doc, on_create_link=Doc.create)


def test_create_link_returning_something_a_link_cannot_hold_is_refused(caplog):
    t = Tester(
        App(Doc(), lambda s: (yield BlockEditor(s.doc, on_change=Doc.got, on_create_link=Doc.create_bad, key="ed")))
    )
    t.send("ed", "create_link", "x")
    assert "on_create_link returns the id" in caplog.text
    t.close()


def test_gutter_is_a_checked_css_variable_and_merges_with_the_css_prop():
    ed = editor(gutter="2rem", css={"--x": "1"})
    assert ed.props["css"] == {"--x": "1", "--blocks-gutter": "2rem"}
    with pytest.raises(ValueError, match="gutter"):
        editor(gutter="wide")


def test_note_header_inset_and_placeholder():
    h = NoteHeader("", inset="2rem", placeholder="No name")
    assert h.props["css"] == {"--note-inset": "2rem"}
    assert "No name" in str(h.to_json())
    with pytest.raises(ValueError, match="inset"):
        NoteHeader("x", inset="wide")


def test_note_header_untitled_comes_from_its_own_catalogue_key():
    assert "Untitled" in str(NoteHeader("").to_json())


@pytest.mark.parametrize("mark", ["<u>", "**a ", "[", "~~a", "==a", "*a", "`"])
def test_a_long_run_of_open_marks_is_read_soon(mark: str):
    started = time.perf_counter()
    check_inline(mark * (20_000 // len(mark)))
    assert time.perf_counter() - started < 0.5
