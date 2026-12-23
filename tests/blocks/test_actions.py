"""BlockEditor: the app's own block menu entries (`actions`, `on_action`)."""

import pytest

from ardor import App, Block, BlockEditor, MenuItem, State
from ardor.components.blocks.inline import inline_span
from ardor.testing import Tester

DOC = (Block("a", "paragraph", "One"), Block("b", "todo", "Two"))
ACTIONS = [
    MenuItem("Open as page", key="open", icon="external-link"),
    MenuItem("Archive"),
    MenuItem("Off", disabled=True),
]


class Notes(State):
    seen: tuple[str, ...] = ()

    def act(self, block_id: str, key: object) -> None:
        self.seen = (*self.seen, f"{block_id} {key}")

    def group(self, block_ids: tuple[str, ...], key: object) -> None:
        self.seen = (*self.seen, f"{'+'.join(block_ids)} {key}")

    def piece(self, block_id: str, start: int, end: int, key: object) -> None:
        self.seen = (*self.seen, f"{block_id} {start}:{end} {key}")


def make() -> Tester[Notes]:
    return Tester(App(Notes(), lambda s: BlockEditor(DOC, actions=ACTIONS, on_action=Notes.act, key="ed")))


def test_action_reaches_on_action_with_the_block_id_and_the_item_key():
    t = make()
    t.send("ed", "action", ["b", "open"])
    t.send("ed", "action", ["a", 1])  # no key=: the index
    assert t.state.seen == ("b open", "a 1")
    assert [e["text"] for e in t.find("ed").props["actions"]] == ["Open as page", "Archive", "Off"]


@pytest.mark.parametrize("bad", [["x", "open"], ["a", "nope"], ["a", 2], ["a", True], ["a", ["open"]], ["a"], None])
def test_action_outside_the_document_or_the_menu_is_refused(bad):
    t = make()
    t.send("ed", "action", bad)
    assert t.state.seen == ()


def test_slash_entry_reaches_on_slash_and_one_that_is_off_or_unknown_is_refused():
    t = Tester(App(Notes(), lambda s: BlockEditor(DOC, slash=ACTIONS, on_slash=Notes.act, key="ed")))
    assert [e["text"] for e in t.find("ed").props["slash"]] == ["Open as page", "Archive", "Off"]
    for data in (["a", "open"], ["b", 1], ["a", 2], ["x", "open"], ["a", "nope"]):
        t.send("ed", "slash", data)
    assert t.state.seen == ("a open", "b 1")


def test_slash_takes_only_menu_items_that_name_themselves_and_needs_on_slash():
    with pytest.raises(TypeError, match="on_slash gets"):
        BlockEditor(DOC, slash=[MenuItem("Go", to="home")], on_slash=Notes.act)
    with pytest.raises(ValueError, match="slash needs on_slash"):
        BlockEditor(DOC, slash=[MenuItem("Go")])


def test_actions_take_only_menu_items_that_name_themselves_and_need_on_action():
    with pytest.raises(TypeError, match="on_action gets"):
        BlockEditor(DOC, actions=[MenuItem("Go", on_click=Notes.act)], on_action=Notes.act)
    with pytest.raises(ValueError, match="needs on_action"):
        BlockEditor(DOC, actions=[MenuItem("Go")])


def test_none_means_no_entries_of_the_app():
    props = BlockEditor(DOC, slash=None, actions=None, pages=None, mentions=None).props
    assert [props.get(name) for name in ("slash", "actions", "pages", "mentions")] == [None] * 4


def group() -> Tester[Notes]:
    return Tester(
        App(Notes(), lambda s: BlockEditor(DOC, group_actions=ACTIONS, on_group_action=Notes.group, key="ed"))
    )


def test_group_action_gives_every_id_in_the_order_of_the_document():
    t = group()
    t.send("ed", "group_action", [["b", "a"], "open"])
    assert t.state.seen == ("a+b open",)


@pytest.mark.parametrize(
    "bad",
    [[["a", "x"], "open"], [["a", "a"], "open"], [[], "open"], ["a", "open"], [[["a"]], "open"], [["a"], 2], [["a"]]],
)
def test_group_action_with_an_id_the_document_does_not_hold_or_an_entry_that_is_off_is_refused(bad):
    t = group()
    t.send("ed", "group_action", bad)
    assert t.state.seen == ()


def text() -> Tester[Notes]:
    return Tester(App(Notes(), lambda s: BlockEditor(DOC, text_actions=ACTIONS, on_text_action=Notes.piece, key="ed")))


def test_text_action_gives_the_block_and_the_ends_of_the_selection():
    t = text()
    t.send("ed", "text_action", ["a", 0, 3, "open"])
    assert t.state.seen == ("a 0:3 open",)


@pytest.mark.parametrize(
    "bad",
    [
        ["x", 0, 1, "open"],
        ["a", 0, 4, "open"],
        ["a", -1, 2, "open"],
        ["a", 2, 2, "open"],
        ["a", 2, 1, "open"],
        ["a", False, True, "open"],
        ["a", 0, 1.5, "open"],
        ["a", 0, 1, 2],
        ["a", 0, 1],
        None,
    ],
)
def test_text_action_outside_the_text_of_the_block_is_refused(bad):
    t = text()
    t.send("ed", "text_action", bad)
    assert t.state.seen == ()


@pytest.mark.parametrize(
    ("marked", "piece"),
    [
        ("a <u>|c</u> d|", "<u>c</u> d"),
        ("a **b|ol|d** c", "ol"),
        ("a **bo|ld** c| d", "**bold** c"),
        ("a **x *y|z* w|** c", "*yz* w"),
        ("|a [si|te](https://e.com) b", "a [site](https://e.com)"),
        ("a [s|it|e](https://e.com) b", "it"),
        ("a `x*|y*z` b|", "`x*y*z` b"),
        ("a *|*b** c|", "**b** c"),
        ("~~a~~| b |==c==", " b "),
    ],
)
def test_a_selection_that_cuts_a_mark_takes_the_whole_mark(marked, piece):
    start = marked.index("|")
    end = marked.index("|", start + 1) - 1
    plain = marked.replace("|", "")
    start, end = inline_span(plain, start, end)
    assert plain[start:end] == piece


def test_group_and_text_actions_need_their_handlers():
    with pytest.raises(ValueError, match="group_actions needs on_group_action"):
        BlockEditor(DOC, group_actions=[MenuItem("Go")])
    with pytest.raises(TypeError, match=r"on_text_action gets \(block_id, start, end, key\)"):
        BlockEditor(DOC, text_actions=[MenuItem("Go", to="home")], on_text_action=Notes.piece)
