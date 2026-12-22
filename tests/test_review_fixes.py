"""Regressions for defects a review found before 0.0.38."""

import pytest

from ardor import Block, DataField, WorkspaceLayout, WorkspacePane, records_to_csv
from ardor.components.blocks.wire import merge
from ardor.components.dataview.conditions import check_condition
from ardor.components.whiteboard.whiteboard import MAX_SRC, Shape, _merge
from ardor.components.workspace.tree import check_layout, split


def test_whole_document_from_the_page_cannot_name_a_new_local_file() -> None:
    held = (Block(id="a", type="paragraph", text="x"),)
    sent = [{"id": "a", "type": "paragraph", "text": "x"}, {"id": "f", "type": "file", "src": "/etc/passwd"}]
    with pytest.raises(ValueError, match="local file"):
        merge(held, sent)


def test_board_keeps_a_large_image_the_app_holds_but_the_page_cannot_send_one() -> None:
    big = "data:image/png;base64," + "A" * (MAX_SRC + 10)
    held = (Shape(id="i", type="image", x=0, y=0, w=10, h=10, src=big),)
    assert _merge(held, {"order": ["i"], "shapes": [{"id": "i", "x": 5}]})[0].src == big
    with pytest.raises(ValueError, match="too large"):
        _merge(held, {"order": ["i", "j"], "shapes": [{"id": "j", "type": "image", "src": big}]})


def test_text_bound_on_a_formula_filter_is_refused() -> None:
    field = DataField("total", type="formula", formula="1 + 1")
    with pytest.raises(ValueError, match="does not fit"):
        check_condition("range", ("a", "z"), field)


def test_split_never_returns_a_layout_check_layout_refuses() -> None:
    layout = WorkspaceLayout(WorkspacePane(("a", "b", "c", "d", "e", "f"), "a"))
    docs = set("abcdef")
    done = 0
    for doc, way in zip("bcdef", ("horizontal", "vertical") * 3, strict=False):
        try:
            layout = split(layout, doc, way)
        except ValueError:
            break
        check_layout(layout, docs)
        done += 1
    assert done >= 2


def test_csv_keeps_a_leading_quote_through_a_round_trip() -> None:
    fields = [DataField("note")]
    text = records_to_csv(fields, [{"id": 1, "note": "'=SUM(A1)"}])
    assert "''=SUM(A1)" in text
