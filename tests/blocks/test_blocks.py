"""BlockEditor: validation of what arrives from the page, state binding, highlighting and markdown round trip."""

import pytest

from ardor import App, Block, BlockEditor, State, blocks_to_markdown, markdown_to_blocks
from ardor.components.blocks.blocks import MAX_BLOCKS, MAX_INDENT, MAX_TEXT
from ardor.testing import Tester

DOC = (
    Block("a", "h1", "Title"),
    Block("b", "paragraph", "With **bold** and [site](https://example.com)"),
    Block("c", "todo", "Done", checked=True),
    Block("d", "code", "x = 1\ny = 2", language="python"),
)


class Doc(State):
    doc: tuple[Block, ...] = DOC
    seen: int = 0

    def got(self, blocks: tuple[Block, ...]) -> None:
        self.doc = blocks
        self.seen += 1


def make(view) -> Tester:
    return Tester(App(Doc(), view))


def bound(s):
    yield BlockEditor(Doc.doc, key="ed")


def handler(s):
    yield BlockEditor(s.doc, on_change=Doc.got, key="ed")


def wire(blocks):
    return [
        {"id": b.id, "type": b.type, "text": b.text, "checked": b.checked, "language": b.language, "indent": b.indent}
        for b in blocks
    ]


def test_bound_field_is_written_with_blocks():
    t = make(bound)
    new = [*wire(DOC), {"id": "e", "type": "bullet", "text": "novo", "checked": False, "language": "", "indent": 1}]
    t.send("ed", "change", new)
    assert t.state.doc[-1] == Block("e", "bullet", "novo", indent=1)
    assert [b["id"] for b in t.find("ed").props["blocks"]] == list("abcde")


def test_handler_receives_validated_tuple():
    t = make(handler)
    t.send("ed", "change", wire(DOC[:2]))
    assert t.state.seen == 1
    assert t.state.doc == DOC[:2]


@pytest.mark.parametrize(
    "bad",
    [
        "texto",
        [{"id": "a", "type": "inexistente"}],
        [{"id": "a"}, {"id": "a"}],  # repeated ids
        [{"id": "", "type": "paragraph"}],
        [{"id": "a", "type": "paragraph", "text": "x" * (MAX_TEXT + 1)}],
        [{"id": "a", "type": "paragraph", "text": "duas\nlinhas"}],
        [{"id": "a"}, "x"],
        [{"type": "paragraph"}],  # no id: TypeError becomes ValueError
        [{"id": "a", "type": "paragraph", "indent": 10**400}],
        [{"id": "a", "type": "bullet", "indent": True}],
        [{"id": "a", "type": "paragraph", "checked": True}],
        [{"id": "a", "type": "paragraph", "language": "py"}],
        [{"id": "a", "type": "paragraph", "indent": 1}],
        [{"id": "a", "type": "bullet", "indent": MAX_INDENT + 1}],
        [{"id": "a", "type": "paragraph", "extra": 1}],
        [{"id": f"i{n}", "type": "paragraph"} for n in range(MAX_BLOCKS + 1)],
    ],
)
def test_invalid_blocks_are_refused(bad):
    t = make(handler)
    t.send("ed", "change", bad)  # the error stays in the session log; the state does not change
    assert (t.state.doc, t.state.seen) == (DOC, 0)


def test_readonly_has_no_change_event():
    t = make(lambda s: (yield BlockEditor(s.doc, readonly=True, key="ed")))
    assert t.find("ed").props["readonly"] is True
    assert "change" not in t.find("ed").to_json().get("on", [])


def test_code_block_ships_highlight_for_the_same_text():
    hl = make(bound).find("ed").props["hl"]
    assert hl["d"][0] == "x = 1\ny = 2"
    assert '<span class="tk-n">1</span>' in hl["d"][1]
    assert set(hl) == {"d"}


def test_markdown_round_trip():
    text = blocks_to_markdown(DOC)
    assert text.splitlines()[0] == "# Title"
    assert "- [x] Done" in text
    assert "```python\nx = 1\ny = 2\n```" in text
    back = markdown_to_blocks(text)
    assert [(b.type, b.text, b.checked, b.language) for b in back] == [
        (b.type, b.text, b.checked, b.language) for b in DOC
    ]


@pytest.mark.parametrize("code", ["```\nx\n```", "a\n  ````py\nb", "~~~\n# x", "x ``` y", ""])
def test_code_with_a_fence_in_it_round_trips(code):
    doc = (Block("b1", "code", code, language="markdown"), Block("b2", "paragraph", "after"))
    assert markdown_to_blocks(blocks_to_markdown(doc)) == doc


def test_tilde_fence_reads_as_code():
    assert [(b.type, b.text, b.language) for b in markdown_to_blocks("~~~py\n```\n~~~\nx")] == [
        ("code", "```", "py"),
        ("paragraph", "x", ""),
    ]


@pytest.mark.parametrize("text", ["~~~old~~ new", "~~~ Section ~~~", "```a``` b"])
def test_a_paragraph_that_starts_like_a_fence_round_trips(text):
    doc = (Block("b1", "paragraph", text), Block("b2", "h1", "after"))
    assert markdown_to_blocks(blocks_to_markdown(doc)) == doc


@pytest.mark.parametrize(("info", "language"), [('py title="a"', "py"), (" c++", "c++"), ("{.py}", "")])
def test_language_of_a_fence_is_its_first_word(info, language):
    assert markdown_to_blocks(f"```{info}\nx\n```") == (Block("b1", "code", "x", language=language),)


def test_markdown_lists_and_callout():
    md = "1. one\n2. two\n  - child\n> [!NOTE] attention\n> quote\n---"
    blocks = markdown_to_blocks(md)
    assert [b.type for b in blocks] == ["number", "number", "bullet", "callout", "quote", "divider"]
    assert blocks[2].indent == 1
    assert blocks_to_markdown(blocks[:2]) == "1. one\n2. two"


@pytest.mark.parametrize("text", ["[1](a)", "[docs](README.md)", "[x](javascript:alert)", "[x](ftp://h)"])
def test_unsafe_or_relative_link_stays_literal_text_and_keeps_the_document(text):
    t = make(handler)
    t.send("ed", "change", [*wire(DOC[:1]), {"id": "z", "type": "paragraph", "text": text}])
    assert t.state.doc[-1] == Block("z", "paragraph", text)
    assert markdown_to_blocks(text)[0].text == text


def test_node_ships_the_text_limit_for_the_page():
    assert make(bound).find("ed").props["max_text"] == MAX_TEXT
