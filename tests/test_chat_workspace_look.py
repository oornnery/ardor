"""Chat and Workspace look props, ChatMessage action visibility, Item inset and DescriptionList values."""

import pytest

from ardor import (
    App,
    Badge,
    Chat,
    ChatMessage,
    DescriptionList,
    Item,
    State,
    Workspace,
    WorkspaceLayout,
    WorkspacePane,
    WorkspaceTab,
)
from ardor.testing import Tester


def build(cls, *args, **kwargs):
    """Builds with values the types refuse: the page, not the checker, is what the check is for."""
    return cls(*args, **kwargs)


LAYOUT = WorkspaceLayout(WorkspacePane(("a",), "a"))
TABS = (WorkspaceTab("a", "A"),)


def test_chat_and_workspace_default_to_the_card_look():
    assert Chat().props["variant"] == "card"
    assert Workspace(LAYOUT, Chat(key="a"), tabs=TABS).props["variant"] == "card"


def test_chat_flush_and_max_width_reach_the_page_as_checked_values():
    chat = Chat(variant="flush", max_width="48rem")
    assert chat.props["variant"] == "flush"
    assert chat.props["max_width"] == "48rem"
    assert Chat(max_width=600).props["max_width"] == "600px"


@pytest.mark.parametrize("bad", ["wide", "40%", -1, True, "1rem; color: red"])
def test_chat_refuses_a_max_width_that_is_not_a_css_length(bad):
    with pytest.raises(ValueError, match="max_width"):
        Chat(max_width=bad)


def test_workspace_tab_height_is_a_checked_css_length_and_variant_is_flush_or_card():
    ws = Workspace(LAYOUT, Chat(key="a"), tabs=TABS, variant="flush", tab_height="2rem")
    assert (ws.props["variant"], ws.props["tab_height"]) == ("flush", "2rem")
    with pytest.raises(ValueError, match="tab_height"):
        Workspace(LAYOUT, Chat(key="a"), tabs=TABS, tab_height="tall")
    with pytest.raises(ValueError, match="variant"):
        build(Workspace, LAYOUT, Chat(key="a"), tabs=TABS, variant="plain")


def test_chat_variant_must_be_card_or_flush():
    with pytest.raises(ValueError, match="variant"):
        build(Chat, variant="plain")


def test_chat_message_actions_follow_hover_unless_asked_to_stay():
    assert "actions_visible" not in ChatMessage("hi").props
    assert ChatMessage("hi", actions_visible="always").props["actions_visible"] == "always"
    with pytest.raises(ValueError, match="actions_visible"):
        build(ChatMessage, "hi", actions_visible="never")


def test_item_inset_is_a_flag_and_refuses_anything_else():
    assert Item(title="x", inset=True).props["inset"] is True
    assert "inset" not in Item(title="x").props
    with pytest.raises(ValueError, match="inset"):
        build(Item, title="x", inset="2rem")


class Page(State):
    pass


def test_description_list_takes_components_as_children_and_text_as_items():
    dl = DescriptionList({"Name": "Ann", "Status": Badge("Active"), "Plan": "Pro"})
    assert dl.props["items"] == [["Name", "Ann"], ["Status", None], ["Plan", "Pro"]]
    assert [c.kind for c in dl.children] == ["badge"]


def test_description_list_with_a_component_builds_through_the_app():
    t = Tester(App(Page(), lambda s: (yield DescriptionList({"Status": Badge("Active")}, key="dl"))))
    assert t.find("dl").children[0].props["text"] == "Active"
    t.close()
