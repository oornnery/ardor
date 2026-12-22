"""Menu with key, CommandPalette text, opening paths, focusing/keeping the window, on_scroll and toast_position."""

from pathlib import Path

import pytest

from ardor import (
    App,
    Button,
    Column,
    CommandPalette,
    DropdownMenu,
    Log,
    MenuItem,
    Scroll,
    ScrollEvent,
    State,
    focus_window,
    keep_open,
    open_path,
    quit_app,
    reveal_path,
)
from ardor.testing import Tester
from ardor.transport import native


class Lab(State):
    picked: str = ""
    typed: str = ""
    submitted: str = ""
    closes: int = 0
    pos: ScrollEvent | None = None
    palette: bool = True

    def pick(self, value: str) -> None:
        self.picked = value

    def query(self, text: str) -> None:
        self.typed = text

    def submit(self, text: str) -> None:
        self.submitted = text

    def scrolled(self, pos: ScrollEvent) -> None:
        self.pos = pos

    def on_close(self) -> None:
        self.closes += 1
        keep_open()

    def open_it(self) -> None:
        open_path(Path(__file__))

    def reveal_it(self) -> None:
        reveal_path(Path(__file__))

    def open_missing(self) -> None:
        open_path("/does/not/exist")

    def open_url(self) -> None:
        open_path("https://example.com")

    def focus_it(self) -> None:
        focus_window()

    def quit_it(self) -> None:
        quit_app()


def view(s: Lab):
    yield DropdownMenu(
        "Menu",
        items=[MenuItem("Save", Lab.pick, "save", key="save"), MenuItem("Open", Lab.pick, "open")],
        key="menu",
    )
    yield CommandPalette(
        open=Lab.palette, items=[MenuItem("Open", Lab.pick, "open")], on_query=Lab.query, on_submit=Lab.submit,
        submit_label="Call {query}", key="palette",
    )  # fmt: skip
    yield Scroll(Column(), on_scroll=Lab.scrolled, key="scroll")
    yield Log("a", on_scroll=Lab.scrolled, key="log")
    for name in ("open_it", "reveal_it", "open_missing", "open_url", "focus_it", "quit_it"):
        yield Button(name, on_click=getattr(Lab, name), key=name)


def test_menu_item_key_names_the_event():
    t = Tester(App(Lab(), view))
    node = t.find("menu")
    assert node.props["items"][0]["i"] == "save"
    assert node.props["items"][1]["i"] == 1
    assert "item:save" in node.events
    t.send("menu", "item:save")
    assert t.state.picked == "save"
    t.close()


def test_menu_item_key_is_validated():
    with pytest.raises(ValueError, match="key="):
        MenuItem("x", key="1")
    with pytest.raises(ValueError, match="repeated"):
        DropdownMenu("m", items=[MenuItem("a", key="k"), MenuItem("b", key="k")])


def test_palette_hands_the_text_to_python():
    t = Tester(App(Lab(), view))
    assert t.find("palette").props["submit_label"] == "Call {query}"
    t.send("palette", "query", "ana")
    t.send("palette", "submit", "11 99999")
    assert (t.state.typed, t.state.submitted) == ("ana", "11 99999")
    t.close()


def test_palette_with_on_query_is_not_filtered_by_the_page():
    t = Tester(App(Lab(), view))
    assert t.find("palette").props["search"] is True
    assert "search" not in CommandPalette(items=[MenuItem("Open")]).props
    t.close()


def test_palette_text_is_validated():
    t = Tester(App(Lab(), view))
    t.send("palette", "query", "x" * 300)
    t.send("palette", "submit", 5)
    assert t.state.typed == t.state.submitted == ""
    t.close()
    with pytest.raises(ValueError, match="query"):
        CommandPalette(on_submit=Lab.submit, submit_label="no text")


def test_open_and_reveal_path_are_recorded_by_the_tester():
    t = Tester(App(Lab(), view))
    t.click("open_it")
    t.click("reveal_it")
    here = str(Path(__file__).resolve())
    assert t.opened == [("open", here), ("reveal", here)]
    t.close()


def test_open_path_refuses_missing_paths_and_urls():
    t = Tester(App(Lab(), view))
    t.click("open_missing")
    t.click("open_url")
    assert t.opened == []
    errors = [p[1]["text"] for p in t.patches if p[0] == "toast"]
    assert len(errors) == 2
    t.close()


@pytest.mark.parametrize("reveal", [False, True])
def test_native_open_path_hands_a_file_uri_to_the_system(monkeypatch, reveal):
    calls: list[str] = []
    monkeypatch.setattr(native.webbrowser, "open", lambda uri: calls.append(uri) or True)
    target = Path("/srv/a/b.txt").resolve()  # Windows adds the drive
    native.NativeTransport().open_path("/srv/a/b.txt", reveal=reveal)
    assert calls == [(target.parent if reveal else target).as_uri()]


def test_native_open_path_fails_clearly_when_the_system_refuses(monkeypatch):
    monkeypatch.setattr(native.webbrowser, "open", lambda uri: False)
    with pytest.raises(OSError, match="did not open"):
        native.NativeTransport().open_path("/srv/x", reveal=False)


def test_focus_window_asks_the_transport():
    t = Tester(App(Lab(), view))
    t.click("focus_it")
    assert {"op": "window", "action": "focus", "arg": None} in t.transport.messages
    t.close()


def test_keep_open_cancels_the_close_but_quit_app_does_not():
    t = Tester(App(Lab(), view, on_close=Lab.on_close))
    assert t.try_close() is False
    assert t.try_close() is False
    assert t.state.closes == 2
    t.click("quit_it")
    assert t.transport.closed
    assert t.try_close() is True  # quit_app really closes, even with keep_open() in on_close
    t.close()


def test_scroll_event_is_validated_and_delivered():
    t = Tester(App(Lab(), view))
    good = {"top": 40, "at_top": False, "at_bottom": True}
    t.send("scroll", "scroll", good)
    assert t.state.pos == ScrollEvent(40, False, True)
    t.send("log", "scroll", {"top": 0, "at_top": True, "at_bottom": False})
    assert t.state.pos == ScrollEvent(0, True, False)
    for bad in ({"top": -1, "at_top": True, "at_bottom": False}, {"top": 1}, "x", {**good, "at_top": 1}):
        t.send("scroll", "scroll", bad)
    assert t.state.pos == ScrollEvent(0, True, False)
    t.close()


@pytest.mark.parametrize("bad", ["middle"])
def test_toast_position_goes_to_the_page_and_is_validated(bad):
    assert App(Lab(), view).page_config("light")["toast_position"] == "bottom-right"
    assert App(Lab(), view, toast_position="top-center").page_config("light")["toast_position"] == "top-center"
    with pytest.raises(ValueError, match="toast_position"):
        App(Lab(), view, toast_position=bad)
