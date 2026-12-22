"""Chat, ChatMessage and ChatInput: order, roles, send, stop and pending, through the whole app."""

import pytest

from ardor import App, Chat, ChatInput, ChatMessage, ChatSuggestions, ChatThinking, ChatTool, Field, State
from ardor.testing import Tester


class Talk(State):
    composer: Field = Field()
    sent: tuple[str, ...] = ()
    busy: bool = False
    stops: int = 0
    waiting: bool = True

    def send(self, text: str) -> None:
        self.sent = (*self.sent, text)

    def stop(self) -> None:
        self.stops += 1


def view(s: Talk):
    with Chat(key="chat"):
        yield ChatMessage("Hi", role="user", name="Ana", key="m0")
        yield ChatMessage("**Hello!** `x<y`", role="assistant", avatar=True, name="Cool Bot", key="m1")
        yield ChatMessage("", pending=s.waiting, key="m2")
    yield ChatInput(s.composer, on_submit=Talk.send, loading=s.busy, on_stop=Talk.stop, key="in")


def test_chat_keeps_order_and_roles():
    t = Tester(App(Talk(), view))
    chat = t.find("chat")
    assert [m.props["role"] for m in chat.children] == ["user", "assistant", "assistant"]
    assert [m.key for m in chat.children] == ["m0", "m1", "m2"]
    assert chat.children[1].props["initials"] == "CB"
    assert "<strong>Hello!</strong>" in chat.children[1].props["html"]
    assert "x&lt;y" in chat.children[1].props["html"]


@pytest.mark.parametrize("bad", ["bot"])
def test_invalid_role_raises(bad):
    with pytest.raises(ValueError, match="role"):
        ChatMessage("x", role=bad)


def test_pending_shows_only_while_waiting():
    t = Tester(App(Talk(), view))
    assert t.find("m2").props["pending"] is True
    assert "pending" not in t.find("m0").props


def test_submit_delivers_text_and_ignores_empty():
    t = Tester(App(Talk(), view))
    t.type("in", "oi")
    assert t.state.composer.value == "oi"
    t.send("in", "submit", "oi")
    t.send("in", "submit", "   ")
    assert t.state.sent == ("oi",)


def test_loading_swaps_to_stop():
    t = Tester(App(Talk(busy=True), view))
    assert t.find("in").props["loading"] is True
    t.send("in", "stop")
    assert t.state.stops == 1
    assert "loading" not in Tester(App(Talk(), view)).find("in").props


# ---------------------------------------------------------------- attachments, actions and agent blocks


class Rich(State):
    files: tuple[tuple[str, int | None], ...] = (("a.txt", 2048),)
    got: tuple[dict, ...] = ()
    removed: int = -1
    sent: tuple[str, ...] = ()
    retries: int = 0
    edited: str = ""
    way: str = ""
    picked: str = ""

    def attach(self, files: tuple[dict, ...]) -> None:
        self.got = files

    def remove(self, index: int) -> None:
        self.removed = index

    def send(self, text: str) -> None:
        self.sent = (*self.sent, text)

    def retry(self) -> None:
        self.retries += 1

    def edit(self, text: str) -> None:
        self.edited = text

    def rate(self, way: str) -> None:
        self.way = way

    def pick(self, text: str) -> None:
        self.picked = text


def rich_view(s: Rich):
    with ChatMessage("oi", role="user", on_edit=Rich.edit, key="u"):
        pass
    with ChatMessage("ok", on_copy=True, on_retry=Rich.retry, on_feedback=Rich.rate, feedback="up", key="a"):
        yield ChatThinking("pensei", duration=1.5, key="think")
        yield ChatTool("busca", status="done", input={"q": "x"}, output="ok", key="tool")
    yield ChatSuggestions("Um", "Dois", on_pick=Rich.pick, key="sug")
    yield ChatInput(
        "", on_submit=Rich.send, attachments=s.files, on_attach=Rich.attach, on_remove=Rich.remove, key="in"
    )


def rich() -> Tester:
    return Tester(App(Rich(), rich_view))


def test_attachments_become_chips_with_sizes():
    chips = rich().find("in").props["attachments"]
    assert chips == [{"name": "a.txt", "size": "2 KB"}]
    assert ChatInput(attachments=["x"]).props["attachments"] == [{"name": "x", "size": None}]


def test_attachment_list_is_validated():
    with pytest.raises(ValueError, match="at most"):
        ChatInput(attachments=["x"] * 11)
    with pytest.raises(ValueError, match="file name"):
        ChatInput(attachments=["x" * 256])


def test_submit_with_attachment_allows_empty_text():
    t = rich()
    t.send("in", "submit", "")
    assert t.state.sent == ("",)
    plain = Tester(App(Talk(), view))
    plain.send("in", "submit", "")
    assert plain.state.sent == ()


def test_remove_delivers_a_valid_index_only():
    t = rich()
    t.send("in", "remove", 0)
    assert t.state.removed == 0
    for bad in (1, -1, True, "0", None):
        t.send("in", "remove", bad)
    assert t.state.removed == 0


def test_pasted_files_arrive_as_name_size_and_type():
    t = rich()
    t.send("in", "attach", [{"name": "image.png", "size": 10, "type": "image/png", "path": "/etc/passwd"}])
    assert t.state.got == ({"name": "image.png", "size": 10, "type": "image/png"},)


@pytest.mark.parametrize(
    "bad",
    [
        "x",
        [],
        [{"name": "a", "size": 1}] * 11,
        [{"name": "", "size": 1}],
        [{"name": "a" * 256, "size": 1}],
        [{"name": "../etc/passwd", "size": 1}],
        [{"name": "..", "size": 1}],
        [{"name": "a\\b.png", "size": 1}],
        [{"name": "a\nb", "size": 1}],
        [{"name": "a", "size": -1}],
        [{"name": "a", "size": True}],
        [{"name": "a", "size": 1, "type": 5}],
        ["a.png"],
    ],
)
def test_bad_attach_data_is_refused(bad):
    t = rich()
    t.send("in", "attach", bad)
    assert t.state.got == ()


def test_picked_and_dropped_paths_carry_real_path(tmp_path):
    (tmp_path / "a.png").write_bytes(b"12345")
    t = rich()
    t.drop("in", [str(tmp_path / "a.png"), "relativo.png", str(tmp_path)])
    (file,) = t.state.got
    assert (file["name"], file["size"], file["type"], file["path"]) == (
        "a.png",
        5,
        "image/png",
        str(tmp_path / "a.png"),
    )


def test_attach_button_only_with_on_attach():
    assert rich().find("in").props["attachable"] is True
    assert "attachable" not in Tester(App(Talk(), view)).find("in").props


def test_message_actions_flags_and_events():
    t = rich()
    props = t.find("a").props
    assert (props["copy"], props["retry"], props["rate"], props["feedback"]) == (True, True, True, "up")
    assert "copy" not in t.find("u").props
    t.send("a", "retry")
    t.send("a", "feedback", "down")
    t.send("a", "feedback", "meh")
    t.send("u", "edit", "new text")
    t.send("u", "edit", "   ")
    assert (t.state.retries, t.state.way, t.state.edited) == (1, "down", "new text")


@pytest.mark.parametrize("bad_feedback", ["meh"])
def test_edit_only_for_user_and_feedback_value_is_checked(bad_feedback):
    with pytest.raises(ValueError, match="on_edit"):
        ChatMessage("x", on_edit=lambda s, t: None)
    with pytest.raises(ValueError, match="feedback"):
        ChatMessage("x", feedback=bad_feedback)


@pytest.mark.parametrize("bad_status", ["oi"])
def test_thinking_and_tool_props(bad_status):
    t = rich()
    think, tool = t.find("think").props, t.find("tool").props
    assert think["duration"] == 1.5
    assert (tool["status"], tool["input"], tool["output"]) == ("done", '{\n  "q": "x"\n}', "ok")
    assert [c.key for c in t.find("a").children] == ["think", "tool"]
    with pytest.raises(ValueError, match="status"):
        ChatTool("x", status=bad_status)
    with pytest.raises(ValueError, match="duration"):
        ChatThinking("x", duration=-1)
    assert ChatThinking("x", pending=True).props["pending"] is True


def test_suggestion_must_be_one_offered():
    t = rich()
    t.send("sug", "pick", "Dois")
    t.send("sug", "pick", "Outro")
    t.send("sug", "pick", 1)
    assert t.state.picked == "Dois"
    with pytest.raises(ValueError, match="suggestion"):
        ChatSuggestions("")
