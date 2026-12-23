"""BlockEditor: the app's own block menu entries (`actions`, `on_action`)."""

import pytest

from ardor import App, Block, BlockEditor, MenuItem, State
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
