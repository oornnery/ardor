"""BlockEditor: toggle, table, image, columns, inline marks, page links, mentions and the document helpers."""

from collections.abc import MutableMapping

import pytest

from ardor import App, Block, BlockEditor, State, block_links, block_outline, blocks_to_markdown, markdown_to_blocks
from ardor.components.blocks.blocks import MAX_CELL, MAX_DEPTH, MAX_HELD_SRC, MAX_ROWS, MAX_TABLE_COLS
from ardor.testing import Tester

PNG = "data:image/png;base64,iVBORw0KGgo="
DOC = (
    Block("t", "toggle", "Title [Home](page:home)", open=True),
    Block("k", "paragraph", "inside", parent="t"),
    Block("g", "table", rows=(("a", "b"), ("1", "2")), header=True),
    Block("i", "image", "cap", src="https://example.com/a.png", width=50),
    Block("c", "columns", cols=3),
    Block("c0", "h2", "Left [@ana](mention:ana)", parent="c"),
    Block("c2", "paragraph", "Right [Docs](page:docs) and [Home](page:home)", parent="c", col=2),
)


class Doc(State):
    doc: tuple[Block, ...] = DOC
    opened: str = ""

    def got(self, blocks: tuple[Block, ...]) -> None:
        self.doc = blocks

    def open_page(self, page_id: str) -> None:
        self.opened = page_id


def make() -> Tester:
    return Tester(
        App(Doc(), lambda s: (yield BlockEditor(s.doc, on_change=Doc.got, on_open_page=Doc.open_page, key="ed")))
    )


def wire(blocks):
    return [
        {k: (list(map(list, v)) if k == "rows" else v) for k, v in b.__dict__.items()} if hasattr(b, "__dict__") else b
        for b in blocks
    ]


def send(t: Tester, blocks: list[dict]) -> None:
    t.send("ed", "change", blocks)


def raw(**kw):
    return {"id": "x", "type": "paragraph", **kw}


@pytest.mark.parametrize(
    "bad",
    [
        raw(type="toggle", open="yes"),
        raw(type="table", rows=[]),
        raw(type="table", rows=[["a"], ["b", "c"]]),  # rows of different length
        raw(type="table", rows=[["a"]] * (MAX_ROWS + 1)),
        raw(type="table", rows=[["a"] * (MAX_TABLE_COLS + 1)]),
        raw(type="table", rows=[["x" * (MAX_CELL + 1)]]),
        raw(type="table", rows=[["a\nb"]]),
        raw(type="table", rows=[[1]]),
        raw(type="table", rows=[["a"]], text="no text in a table"),
        raw(rows=[["a"]]),
        raw(type="image", src="javascript:alert(1)"),
        raw(type="image", src="http://localhost/a.png"),
        raw(type="image", src="data:image/png;base64," + "A" * MAX_HELD_SRC),
        raw(type="image", width=33),
        raw(width=50),
        raw(src="https://example.com/a.png"),
        raw(type="columns", cols=5),
        raw(cols=3),
        raw(parent="missing"),
        raw(parent="x"),  # its own parent
        raw(col=1),  # a column without a parent
    ],
)
def test_invalid_new_blocks_are_refused(bad):
    t = make()
    send(t, [bad])
    assert t.state.doc == DOC


def test_open_on_a_block_that_cannot_fold_is_dropped_not_refused():
    t = make()
    send(t, [*wire(DOC), raw(id="p", open=True), raw(id="q", type="bullet", open=False)])
    assert [(b.id, b.open) for b in t.state.doc[-2:]] == [("p", False), ("q", False)]
    assert t.state.doc[0].open  # the toggle keeps its own


def test_block_fields_lists_the_types_that_may_set_each_field():
    from ardor import BLOCK_FIELDS

    assert BLOCK_FIELDS["open"] == ("toggle",)
    assert "checked" in BLOCK_FIELDS
    assert not isinstance(BLOCK_FIELDS, MutableMapping)
    with pytest.raises(ValueError, match="only applies"):
        Block("p", "paragraph", checked=True)


def test_open_on_a_block_that_cannot_fold_is_dropped_at_construction():
    assert Block("p", "paragraph", open=True) == Block("p", "paragraph")
    assert not Block("p", "bullet", open=True).open
    assert Block("t", "toggle", open=True).open


def test_children_must_name_a_container_and_a_real_column():
    t = make()
    for kids in (
        [raw(id="p"), raw(id="q", parent="p")],  # parent is a paragraph
        [raw(id="p", type="toggle"), raw(id="q", parent="p", col=1)],  # a toggle has one column
        [raw(id="p", type="columns"), raw(id="q", parent="p", col=2)],  # 2 columns: 0 and 1
    ):
        send(t, kids)
        assert t.state.doc == DOC


def test_nesting_has_a_depth_limit():
    chain = [raw(id="b0", type="toggle")]
    chain += [raw(id=f"b{n}", type="toggle", parent=f"b{n - 1}") for n in range(1, MAX_DEPTH + 2)]
    t = make()
    send(t, chain)
    assert t.state.doc == DOC
    send(t, chain[: MAX_DEPTH + 1])
    assert len(t.state.doc) == MAX_DEPTH + 1


def test_valid_document_round_trips_through_the_wire():
    t = make()
    new = [*wire(DOC), raw(id="z", type="image", src=PNG)]
    send(t, new)
    assert (t.state.doc[-1].src, t.state.doc[:-1]) == (PNG, DOC)


def test_old_documents_still_load():
    t = make()
    send(t, [{"id": "a", "type": "bullet", "text": "x", "checked": False, "language": "", "indent": 1}])
    assert t.state.doc == (Block("a", "bullet", "x", indent=1),)


@pytest.mark.parametrize(
    "text",
    [
        "[x](color:pink)",
        "[x](page:a<b)",
        '[x](mention:"onclick=alert1)',
        "**[x](color:nope)**",
    ],
)
def test_bad_marks_are_refused(text):
    t = make()
    send(t, [raw(text=text)])
    assert t.state.doc == DOC


@pytest.mark.parametrize(
    "text",
    [
        "<script>alert(1)</script>",
        '<img src=x onerror="alert(1)">',
        "[x](javascript:alert(1))",
        "[a](page:ok) <b onclick=1>",
    ],
)
def test_hostile_text_is_stored_as_text_and_never_as_markup(text):
    t = make()
    send(t, [raw(text=text)])
    assert t.state.doc == (Block("x", "paragraph", text),)
    props = t.find("ed").props["blocks"][0]
    assert props["text"] == text  # the page draws it with text nodes; there is no html field
    assert "html" not in props


def test_good_marks_are_kept():
    text = "~~a~~ [b](color:success) **[c](page:p-1)** [@d](mention:d) `[e](color:bad)`"
    t = make()
    send(t, [raw(text=text)])
    assert t.state.doc[0].text == text  # the mark inside the code span is not a mark


def test_open_page_runs_only_for_a_linked_id():
    t = make()
    t.send("ed", "open_page", "docs")
    assert t.state.opened == "docs"
    t.send("ed", "open_page", "elsewhere")
    t.send("ed", "open_page", 7)
    assert t.state.opened == "docs"


def test_lists_and_queries_are_shipped():
    seen = []

    def view(s):
        yield BlockEditor(
            DOC,
            pages=["home", ("docs", "The docs", "file-text")],
            mentions=[("ana", "Ana")],
            on_page_query=lambda st, text: seen.append(text),
            key="ed",
        )

    t = Tester(App(Doc(), view))
    props = t.find("ed").props
    assert [p["name"] for p in props["pages"]] == ["home", "docs"]
    assert (props["search_pages"], props["mentions"][0]["description"]) == (True, "Ana")
    t.send("ed", "page_query", "ho")
    assert seen == ["ho"]
    with pytest.raises(ValueError, match="no spaces"):
        BlockEditor(DOC, pages=["has space"])


def test_block_links_in_reading_order_once():
    assert block_links(DOC) == ("home", "docs")
    assert block_links(()) == ()
    code = Block("x", "code", "[a](page:no)")
    assert block_links((code,)) == ()


def test_block_outline_has_headings_without_marks():
    doc = (Block("a", "h1", "**Big** [link](page:p)"), Block("b", "paragraph", "x"), *DOC)
    assert block_outline(doc) == ((1, "Big link", "a"), (2, "Left @ana", "c0"))


def test_markdown_round_trip_of_toggle_table_and_image():
    doc = (
        Block("a", "toggle", "More", open=True),
        Block("b", "bullet", "inside", parent="a"),
        Block("c", "toggle", "Closed", parent="a"),
        Block("d", "paragraph", "deep", parent="c"),
        Block("e", "table", rows=(("h1", "h|2"), ("1", "2")), header=True),
        Block("f", "table", rows=(("x", "y"),)),
        Block("g", "image", "A cat", src="https://example.com/cat.png"),
        Block("h", "paragraph", "See [[home]] and [[docs|the docs]] with @ana."),
    )
    back = markdown_to_blocks(blocks_to_markdown(doc))

    def key(b):
        return (b.type, b.text, b.rows, b.header, b.src, b.open)

    assert [key(b) for b in back][:7] == [key(b) for b in doc][:7]
    assert [b.parent for b in back][:4] == ["", "b1", "b1", "b3"]
    assert back[7].text == "See [home](page:home) and [the docs](page:docs) with [@ana](mention:ana)."
    assert blocks_to_markdown(back).endswith("See [[home]] and [[docs|the docs]] with @ana.")


def test_markdown_columns_are_flattened_and_colours_dropped():
    md = blocks_to_markdown(DOC)
    assert all(x in md for x in ("<details open>", "| a | b |", "![cap](https://example.com/a.png)"))
    assert md.index("Left @ana") < md.index("Right [[docs|Docs]]")
    assert "color:" not in blocks_to_markdown((Block("a", "paragraph", "[x](color:info)"),))


def test_markdown_image_with_unsafe_address_stays_text():
    (b,) = markdown_to_blocks("![x](javascript:alert(1))")
    assert b.type == "paragraph"


def test_shipped_limits_and_every_new_field():
    props = make().find("ed").props
    assert (props["max_rows"], props["max_depth"]) == (MAX_ROWS, MAX_DEPTH)
    toggle = props["blocks"][0]
    assert (toggle["open"], props["blocks"][1]["parent"]) == (True, "t")
