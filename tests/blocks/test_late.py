"""A change the page made before it saw the document the app has now (`gone` in the change)."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

import pytest

from ardor import Block
from ardor.components.blocks.wire import merge, source_cleaner

A, B, C = (Block(i, "paragraph", i) for i in "abc")
X = Block("x", "paragraph", "app")


def new(block_id: str, **more: Any) -> dict[str, Any]:
    """A new block as the page sends it: every field."""
    return asdict(Block(block_id, "paragraph", "new")) | {"rows": []} | more


def late(items: tuple[Block, ...], order: list[str] | None, blocks: list[Any], gone: tuple[str, ...] = ()) -> str:
    out = merge(items, {"order": order, "blocks": blocks, "gone": list(gone)})
    return " ".join(f"{b.id}{f'<{b.parent}' if b.parent else ''}={b.text}" for b in out)


def test_a_block_the_app_removed_stays_out_and_the_other_texts_come_in():
    assert late((A, C), None, [{"id": "b", "text": "bee"}, {"id": "c", "text": "sea"}]) == "a=a c=sea"
    assert late((A, C), ["a", "b", "c", "n"], [{"id": "b", "text": "bee"}, new("n")]) == "a=a c=c n=new"


def test_a_block_the_app_added_stays_where_it_put_it():
    assert late((X, A, B, C), ["a", "n", "b", "c"], [new("n")]) == "x=app a=a n=new b=b c=c"
    assert late((A, X, B, C), ["a", "n", "b", "c"], [new("n")]) == "a=a n=new x=app b=b c=c"
    assert late((A, B, X), ["b", "a"], []) == "b=b a=a x=app"


def test_what_the_page_removed_goes_even_next_to_a_block_of_the_app():
    assert late((A, X, B, C), ["a", "c"], [], gone=("b",)) == "a=a x=app c=c"


def test_a_child_whose_toggle_is_gone_goes_to_the_top_level():
    box, child = Block("t", "toggle"), Block("k", "paragraph", "k", parent="t")
    assert late((A, B), ["a", "b", "t", "n"], [new("n", parent="t")]) == "a=a b=b n=new"
    assert late((A, box, child), ["a"], [], gone=("t",)) == "a=a k=k"


def test_a_field_the_new_type_does_not_have_is_left_out():
    table = Block("a", "table", rows=(("1",),))
    assert late((table, C), None, [{"id": "a", "text": "typed"}, {"id": "c", "text": "sea"}]) == "a= c=sea"
    assert merge((A,), {"order": None, "blocks": [{"id": "a", "checked": True}], "gone": []}) == (A,)


@pytest.mark.parametrize(
    "change",
    [
        {"order": None, "blocks": ["x"]},
        {"order": None, "blocks": [{"id": 1}]},
        {"order": None, "blocks": [{"id": "a", "nope": 1}]},
        {"order": None, "blocks": [{"id": "a", "text": 1}]},
        {"order": None, "blocks": [{"id": "a", "type": []}]},
        {"order": None, "blocks": [{"id": "a", "parent": []}]},
        {"order": None, "blocks": [{"id": "a", "type": "columns", "cols": "9"}, {"id": "b", "parent": "a"}]},
        {"order": None, "blocks": [{"id": "a"}, {"id": "a"}]},
        {"order": [[], "a"], "blocks": [], "gone": [[]]},
        {"order": ["a", "a"], "blocks": []},
        {"order": ["a", "b"], "blocks": [new("v", type="view", text="")]},
        {"order": ["a", "b", "v"], "blocks": [new("v", type="view", text="")]},
        {"order": ["a", "b", "f"], "blocks": [new("f", type="file", text="", src="file:///etc/passwd")]},
    ],
)
def test_a_broken_change_is_still_refused(change: dict[str, Any]):
    with pytest.raises(ValueError, match=r"."):
        merge((A, B), {"gone": [], **change})


def test_text_typed_in_a_source_comes_in_when_the_app_removed_another_block_of_it():
    clean = source_cleaner({"s": (A, C)})
    data = {"id": "s", "order": None, "blocks": [{"id": "b", "text": "x"}, {"id": "c", "text": "sea"}], "gone": []}
    ((source, changes),) = [clean(data)]
    assert source == "s"
    assert [(c.kind, c.id) for c in changes] == [("update", "c")]
