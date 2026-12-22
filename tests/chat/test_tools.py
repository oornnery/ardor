"""The ChatInput tools menu, `queue`, the ChatUsage popover data, DropdownMenu look and NavAction."""

import pytest

from ardor import (
    App,
    ChatInput,
    ChatToolOption,
    ChatUsage,
    DropdownMenu,
    MenuItem,
    NavAction,
    NavItem,
    State,
)
from ardor.testing import Tester

TOOLS = [ChatToolOption("search", "Search", icon="globe", checked=True), ChatToolOption("code", "Code")]


class Chat(State):
    seen: tuple[tuple[str, bool], ...] = ()
    sent: tuple[str, ...] = ()

    def tool(self, tool: str, on: bool) -> None:
        self.seen = (*self.seen, (tool, on))

    def send(self, text: str) -> None:
        self.sent = (*self.sent, text)


def view(s: Chat):
    yield ChatInput("", tools=TOOLS, on_tools=Chat.tool, loading=True, queue=True, on_submit=Chat.send, key="in")


def test_the_tools_menu_is_the_first_control_and_a_check_reports_the_tool_and_its_state():
    t = Tester(App(Chat(), view))
    menu = t.find("chat-tools")
    assert menu.kind == "dropdown-menu"
    assert menu.props["trigger"] == "Tools · 1"
    assert [i["text"] for i in menu.props["items"]] == ["Search", "Code"]
    t.send("chat-tools", "item:1", True)
    t.send("chat-tools", "item:0", False)
    assert t.state.seen == (("code", True), ("search", False))
    t.send("chat-tools", "item:0", "yes")  # not a boolean: refused, the handler does not run
    assert len(t.state.seen) == 2


def test_queue_keeps_the_prop_and_submit_still_reaches_the_handler_while_loading():
    t = Tester(App(Chat(), view))
    assert t.find("in").props["queue"] is True
    assert t.find("in").props["loading"] is True
    t.send("in", "submit", "next one")
    assert t.state.sent == ("next one",)
    assert "queue" not in ChatInput("").props


@pytest.mark.parametrize(
    "kwargs",
    [
        {"tools": TOOLS},
        {"on_tools": Chat.tool},
        {"tools": [*TOOLS, ChatToolOption("code", "Again")], "on_tools": Chat.tool},
    ],
)
def test_tools_and_on_tools_go_together_with_different_ids(kwargs):
    with pytest.raises(ValueError, match="tools"):
        ChatInput("", **kwargs)


def test_usage_without_details_stays_a_plain_ring_and_with_them_lists_the_numbers_and_the_items():
    assert ChatUsage(12_400, 200_000).props.get("details") is None
    details = ChatUsage(
        12_400,
        200_000,
        input=10_000,
        output=2_400,
        cache=1_500,
        cost="$0.04",
        items=["a.py", ("b.pdf", "3k", "paperclip")],
    ).props["details"]
    assert details["rows"] == [
        ["Tokens", "12.4k / 200k (6%)"],
        ["Input", "10k"],
        ["Output", "2.4k"],
        ["Cache", "1.5k"],
        ["Cost", "$0.04"],
    ]
    assert [(i["name"], i["detail"], bool(i["icon"])) for i in details["items"]] == [
        ("a.py", None, False),
        ("b.pdf", "3k", True),
    ]
    with pytest.raises(ValueError, match="ChatUsage"):
        ChatUsage(1, 10, output=-1)


def test_dropdown_menu_takes_the_variant_and_size_of_its_trigger():
    assert DropdownMenu("More").props["variant"] == "outline"
    menu = DropdownMenu("More", variant="ghost", size="sm")
    assert (menu.props["variant"], menu.props["size"]) == ("ghost", "sm")


def test_a_nav_action_holds_the_item_that_grows_and_the_action():
    item = NavItem("Inbox")
    action = DropdownMenu(trigger_icon="ellipsis", items=[MenuItem("Mark")])
    row = NavAction(item, action)
    assert row.kind == "nav-row"
    assert row.children == [item, action]
    assert item.props["grow"] is True
