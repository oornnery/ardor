"""What an LLM chat adds: composer controls and triggers, usage, meta, status, sources, approval, versions."""

import pytest

from ardor import (
    App,
    Chat,
    ChatInput,
    ChatMessage,
    ChatSources,
    ChatTool,
    ChatUsage,
    Field,
    Select,
    State,
    Toggle,
)
from ardor.testing import Tester

COMMANDS = ["clear", ("model", "Switch model"), ("help", "List commands", "circle-help")]


class Llm(State):
    composer: Field = Field()
    model: str = "a"
    ran: tuple[str, ...] = ()
    queries: tuple[str, ...] = ()
    allowed: int = 0
    denied: int = 0
    version: int = 1

    def run(self, name: str) -> None:
        self.ran = (*self.ran, name)

    def search(self, text: str) -> None:
        self.queries = (*self.queries, text)

    def allow(self) -> None:
        self.allowed += 1

    def deny(self) -> None:
        self.denied += 1

    def pick(self, number: int) -> None:
        self.version = number


def view(s: Llm):
    with Chat():
        yield ChatMessage(
            "Answer",
            ChatSources(("Docs", "https://example.com/a")),
            meta=["Sonnet", ("timer", "3s")],
            version=(s.version, 3),
            on_version=Llm.pick,
            attachments=["a.txt", ("b.pdf", 2048)],
            streaming=True,
            pending="Searching…",
            key="m",
        )
        yield ChatTool("rm", status="waiting", input="x", on_approve=Llm.allow, on_deny=Llm.deny, key="tool")
    yield ChatInput(
        s.composer,
        Select(Llm.model, [("a", "A"), ("b", "B")], size="sm"),
        Toggle(False, "Web"),
        ChatUsage(12_400, 200_000),
        commands=COMMANDS,
        mentions=["a.py", ("b.py", "Beta")],
        on_command=Llm.run,
        on_mention_query=Llm.search,
        key="in",
    )


def make() -> Tester:
    return Tester(App(Llm(), view))


def test_controls_are_children_of_the_composer():
    t = make()
    assert [c.kind for c in t.find("in").children] == ["select", "toggle", "chat-usage"]


def test_commands_and_mentions_become_entries_with_optional_description_and_icon():
    props = make().find("in").props
    assert [c["name"] for c in props["commands"]] == ["clear", "model", "help"]
    assert props["commands"][1]["description"] == "Switch model"
    assert props["commands"][0]["icon"] is None
    assert props["commands"][2]["icon"]
    assert [m["name"] for m in props["mentions"]] == ["a.py", "b.py"]
    assert props["run_command"] is True


def test_command_event_delivers_only_an_offered_name():
    t = make()
    t.send("in", "command", "model")
    for bad in ("rm", "", None, 1, ["model"]):
        t.send("in", "command", bad)
    assert t.state.ran == ("model",)


def test_mention_query_is_text_with_a_length_cap():
    t = make()
    t.send("in", "mention_query", "src/")
    t.send("in", "mention_query", "x" * 201)
    t.send("in", "mention_query", 5)
    assert t.state.queries == ("src/",)


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"commands": ["a b"]}, "no spaces"),
        ({"commands": [("a", "d", "x", "y")]}, "name or"),
        ({"commands": [""]}, "1 to 200"),
        ({"mentions": [("a", 5)]}, "description"),
        ({"on_command": print}, "needs commands"),
        ({"commands": ["x"] * 101}, "at most 100"),
    ],
)
def test_composer_triggers_refuse_bad_items(kwargs, match):
    with pytest.raises(ValueError, match=match):
        ChatInput("", **kwargs)


def test_usage_hint_has_counts_and_percent():
    props = ChatUsage(12_400, 200_000).props
    assert props["tooltip"] == "12.4k of 200k tokens (6%)"
    assert props["pct"] == 6
    assert "tone" not in props
    assert ChatUsage(150_000, 200_000, "words").props["tooltip"] == "150k of 200k words (75%)"


def test_usage_tone_grows_near_the_limit_and_the_ring_stops_at_full():
    assert ChatUsage(150_000, 200_000).props["tone"] == "warning"
    assert ChatUsage(190_000, 200_000).props["tone"] == "danger"
    over = ChatUsage(250_000, 200_000).props
    assert over["pct"] == 100
    assert "125%" in over["tooltip"]


@pytest.mark.parametrize("args", [(-1, 10), (1, 0), (True, 10), (1, float("nan")), ("1", 10)])
def test_usage_refuses_bad_numbers(args):
    with pytest.raises(ValueError, match="ChatUsage"):
        ChatUsage(*args)


def test_message_meta_items_are_texts_or_icon_and_text():
    meta = make().find("m").props["meta"]
    assert [(m["text"], bool(m["icon"])) for m in meta] == [("Sonnet", False), ("3s", True)]
    for bad in ([""], [5], ["x"] * 9):
        with pytest.raises((ValueError, TypeError)):
            ChatMessage("x", meta=bad)


def test_pending_takes_a_status_text_and_streaming_a_flag():
    props = make().find("m").props
    assert props["pending"] == "Searching…"
    assert props["streaming"] is True


@pytest.mark.parametrize(("bad", "match"), [({"pending": 3}, "pending"), ({"streaming": "yes"}, "streaming")])
def test_pending_and_streaming_refuse_the_wrong_type(bad, match):
    with pytest.raises(ValueError, match=match):
        ChatMessage("x", **bad)


def test_sources_carry_number_order_title_url_and_host():
    items = make().find("m").children[0].props["items"]
    assert items == [{"title": "Docs", "url": "https://example.com/a", "host": "example.com"}]
    host = ChatSources(("T", "http://www.example.org:8080/x?q=1")).props["items"][0]["host"]
    assert host == "example.org"


@pytest.mark.parametrize(
    "source",
    [
        ("T", "javascript:alert(1)"),
        ("T", "file:///etc/passwd"),
        ("T", "https://"),
        ("T", "https://a b.com"),
        ("T", "ftp://example.com"),
        ("", "https://example.com"),
        ("T",),
        "ab",
    ],
)
def test_sources_refuse_anything_but_http_links(source):
    with pytest.raises(ValueError, match="ChatSources"):
        ChatSources(source)


def test_tool_waiting_has_buttons_only_for_the_handlers_given():
    props = make().find("tool").props
    assert props["status"] == "waiting"
    assert props["approve"] is True
    assert props["deny"] is True
    assert "approve" not in ChatTool("x", status="waiting", on_deny=print).props


def test_approve_and_deny_take_no_data():
    t = make()
    t.send("tool", "approve")
    t.send("tool", "deny")
    t.send("tool", "deny")
    assert (t.state.allowed, t.state.denied) == (1, 2)


@pytest.mark.parametrize("bad", ["paused"])
def test_tool_status_still_refuses_unknown_values(bad):
    with pytest.raises(ValueError, match="status"):
        ChatTool("x", status=bad)


def test_version_switch_takes_a_number_inside_the_range():
    t = make()
    assert t.find("m").props["version"] == [1, 3]
    t.send("m", "version", 3)
    assert t.state.version == 3
    for bad in (0, 4, -1, True, "2", None, 1.5):
        t.send("m", "version", bad)
    assert t.state.version == 3


@pytest.mark.parametrize("version", [(0, 3), (4, 3), (1,), "ab", (1.0, 3), (True, 3)])
def test_version_refuses_bad_pairs(version):
    with pytest.raises(ValueError, match="version"):
        ChatMessage("x", version=version)


def test_on_version_needs_version():
    with pytest.raises(ValueError, match="on_version"):
        ChatMessage("x", on_version=print)


def test_message_attachments_use_the_input_chip_format():
    chips = make().find("m").props["attachments"]
    assert chips == [{"name": "a.txt", "size": None}, {"name": "b.pdf", "size": "2 KB"}]
    with pytest.raises(ValueError, match="ChatMessage: at most"):
        ChatMessage("x", attachments=["f"] * 11)
