"""BlockEditor: columns in Markdown. They are written as comments and read back, so the round trip keeps them."""

import pytest

from ardor import Block, blocks_to_markdown, markdown_to_blocks

DOC = (
    Block("h", "h1", "Title"),
    Block("c", "columns", cols=3),
    Block("c0", "h2", "Left", parent="c"),
    Block("c0b", "bullet", "one", parent="c"),
    Block("c0c", "bullet", "two", parent="c"),
    Block("c2", "paragraph", "Right", parent="c", col=2),
    Block("t", "toggle", "More", open=True),
    Block("tc", "columns", parent="t"),
    Block("tc0", "paragraph", "in a column in a toggle", parent="tc"),
    Block("tc1", "todo", "done", checked=True, parent="tc", col=1),
    Block("z", "paragraph", "After"),
)


def shape(blocks):
    """What survives a round trip: types, texts and where each block sits (by position, since ids are new)."""
    index = {b.id: n for n, b in enumerate(blocks)}
    return [(b.type, b.text, b.cols if b.type == "columns" else 0, index.get(b.parent, -1), b.col) for b in blocks]


def test_columns_come_out_in_order_between_comment_markers():
    md = blocks_to_markdown(DOC[:6])
    assert md.split("\n\n") == [
        "# Title",
        "<!-- columns -->",
        "## Left",
        "- one\n- two",
        "<!-- column -->",
        "<!-- column -->",
        "Right",
        "<!-- /columns -->",
    ]


def test_columns_round_trip_keeps_their_count_blocks_and_nesting():
    back = markdown_to_blocks(blocks_to_markdown(DOC))
    assert shape(back) == shape(DOC)


@pytest.mark.parametrize("cols", [2, 3, 4])
def test_empty_columns_keep_their_count(cols):
    back = markdown_to_blocks(blocks_to_markdown((Block("c", "columns", cols=cols),)))
    assert [(b.type, b.cols) for b in back] == [("columns", cols)]


def test_markdown_with_more_columns_than_the_editor_has_puts_the_rest_in_the_last():
    parts = ["<!-- columns -->", "a", "<!-- column -->", "b", "<!-- column -->", "c", "<!-- column -->", "d"]
    md = "\n\n".join([*parts, "<!-- column -->", "e", "<!-- /columns -->"])
    back = markdown_to_blocks(md)
    assert back[0].cols == 4
    assert [b.col for b in back[1:]] == [0, 1, 2, 3, 3]


def test_a_closing_comment_with_nothing_open_is_ignored():
    assert [b.text for b in markdown_to_blocks("a\n\n<!-- /columns -->\n\nb")] == ["a", "<!-- /columns -->", "b"]
