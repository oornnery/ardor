"""Several windows with the same state and the frameless window's TitleBar, through the Tester (no real window)."""

import pytest

from ardor import App, Button, Column, State, Text, confirm, set_theme, toast
from ardor.components.window import TitleBar
from ardor.effects.effects import close_window, open_window, window_open
from ardor.session import Session
from ardor.testing import Tester
from ardor.transport.web import WebTransport


class Board(State):
    count: int = 0

    def inc(self) -> None:
        self.count += 1

    def inspect(self) -> None:
        open_window("inspector", title="Inspetor", size=(400, 300))

    def ghost(self) -> None:
        open_window("nope")

    def hello(self) -> None:
        toast("oi")

    def dark(self) -> None:
        set_theme("dark")

    def ask(self) -> None:
        confirm("Zerar?", Board.reset)

    def reset(self) -> None:
        self.count = 0

    def leave(self) -> None:
        close_window()

    def reopen(self) -> None:
        close_window("inspector")
        open_window("inspector", title="Again")


def main(s: Board):
    with Column():
        yield TitleBar("Principal")
        yield Text(f"aberto: {window_open('inspector')}", key="open")
        yield Button("More", on_click=Board.inc)
        yield Button("Inspetor", on_click=Board.inspect)
        yield Button("Fantasma", on_click=Board.ghost)
        yield Button("Quit", on_click=Board.leave)
        yield Button("Reopen", on_click=Board.reopen)


def inspector(s: Board):
    with Column():
        yield TitleBar(key="bar")
        yield Text(str(s.count), key="count")
        yield Button("More here", on_click=Board.inc)
        yield Button("Hi", on_click=Board.hello)
        yield Button("Escuro", on_click=Board.dark)
        yield Button("Perguntar", on_click=Board.ask)
        yield Button("Close", on_click=Board.leave)


def make(**options) -> Tester[Board]:
    return Tester(App(Board(), main, windows={"inspector": inspector}, **options))


def opened(**options) -> tuple[Tester[Board], Tester[Board]]:
    t = make(**options)
    t.click("Inspetor")
    return t, t.window("inspector")


def test_extra_window_shows_the_same_state_both_ways():
    t, w = opened()
    assert t.windows == ["main", "inspector"]
    assert w.find("count").props["text"] == "0"
    t.click("More")
    assert w.find("count").props["text"] == "1"
    w.click("More here")
    assert t.state.count == 2
    assert w.find("count").props["text"] == "2"


def test_window_open_follows_open_and_close_by_the_user():
    t, w = opened()
    assert t.find("open").props["text"] == "aberto: True"
    w.close()  # the frame's X
    assert t.windows == ["main"]
    assert t.find("open").props["text"] == "aberto: False"
    with pytest.raises(LookupError):
        t.window("inspector")


def test_opening_an_open_window_brings_it_to_front():
    t, w = opened()
    t.click("Inspetor")
    assert t.windows == ["main", "inspector"]
    assert {"op": "window", "action": "focus", "arg": None} in w.transport.messages


def test_screen_effects_go_to_the_window_of_the_event_and_theme_to_all():
    t, w = opened()
    w.click("Hi")
    assert w.toasts == ["oi"]
    assert t.toasts == []
    w.click("Escuro")
    assert ["theme", "dark"] in t.patches
    assert ["theme", "dark"] in w.patches


def test_dialog_opens_and_answers_in_the_window_that_asked():
    t, w = opened()
    t.click("More")
    w.click("Perguntar")
    assert t.dialogs == []
    w.answer("yes")
    assert t.state.count == 0


def test_close_window_without_name_closes_the_window_of_the_event():
    t, w = opened()
    w.click("Close")
    assert t.windows == ["main"]
    assert not t.transport.closed
    t.click("Quit")  # on the main one, closes the app
    assert t.transport.closed


def test_unknown_window_is_reported_and_nothing_opens():
    t = make(dev=True)
    t.click("Fantasma")
    assert t.windows == ["main"]
    assert any("unknown window" in text for text in t.toasts)


def test_main_is_a_reserved_window_name():
    with pytest.raises(ValueError, match="main"):
        App(Board(), main, windows={"main": inspector})


def test_titlebar_without_frameless_has_no_window_buttons():
    t = make()
    bar = t.find("Principal")
    assert "controls" not in bar.props
    assert "window" not in bar.events


def test_titlebar_buttons_control_the_window_they_are_in():
    t = make(frameless=True)
    t.send("Principal", "window", "minimize")
    t.send("Principal", "window", "maximize")
    actions = [m["action"] for m in t.transport.messages if m["op"] == "window"]
    assert actions == ["minimize", "toggle_maximize"]
    t.send("Principal", "window", "close")
    assert t.transport.closed


def test_titlebar_rejects_unknown_buttons():
    t = make(frameless=True, dev=True)
    t.send("Principal", "window", "explode")
    assert not t.transport.closed
    assert any("window button" in text for text in t.toasts)


def test_extra_window_can_be_frameless_and_uses_its_title():
    t = make()
    t.session.submit(t.session.open_window, "inspector", "Inspetor", (400, 300), True).result()
    t.settle()
    w = t.window("inspector")
    bar = w.find("bar")
    assert bar.props["title"] == "Inspetor"
    assert bar.props["controls"] is True
    w.send("bar", "window", "close")
    assert t.windows == ["main"]


def test_a_window_closed_and_opened_again_in_one_handler_stays():
    t, _ = opened()
    t.click("Reopen")
    assert t.windows == ["main", "inspector"]
    assert t.window("inspector").find("count").props["text"] == "0"


def test_web_has_no_frameless_and_no_extra_windows():
    transport = WebTransport()
    session = Session(App(Board(), main, windows={"inspector": inspector}, frameless=True), transport)
    try:
        assert not session.screens["main"].frameless
        with pytest.raises(NotImplementedError, match="native-only"):
            session.submit(session.open_window, "inspector", "Inspetor", (400, 300), False).result()
        assert list(session.screens) == ["main"]
    finally:
        session.stop()
