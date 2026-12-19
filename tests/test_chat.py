"""Chat, ChatMessage e ChatInput: ordem, papéis, envio, parar e pendente, pela app inteira."""

import pytest

from ardor import App, Chat, ChatInput, ChatMessage, Field, State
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
        yield ChatMessage("Oi", role="user", name="Ana", key="m0")
        yield ChatMessage("**Olá!** `x<y`", role="assistant", avatar=True, name="Bot Legal", key="m1")
        yield ChatMessage("", pending=s.waiting, key="m2")
    yield ChatInput(s.composer, on_submit=Talk.send, loading=s.busy, on_stop=Talk.stop, key="in")


def test_chat_keeps_order_and_roles():
    t = Tester(App(Talk(), view))
    chat = t.find("chat")
    assert [m.props["role"] for m in chat.children] == ["user", "assistant", "assistant"]
    assert [m.key for m in chat.children] == ["m0", "m1", "m2"]
    assert chat.children[1].props["initials"] == "BL"
    assert "<strong>Olá!</strong>" in chat.children[1].props["html"]
    assert "x&lt;y" in chat.children[1].props["html"]


def test_invalid_role_raises():
    with pytest.raises(ValueError, match="role"):
        ChatMessage("x", role="bot")  # ty: ignore[invalid-argument-type]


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
