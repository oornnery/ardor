"""`Tester.press` combos, the `--page` flag and `capture` (no window: `run_native` is replaced)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

from ardor import App, Button, State, Text
from ardor.testing import Tester, capture


class Counter(State):
    n: int = 0

    def add(self) -> None:
        self.n += 1


def home(s: Counter):
    yield Text(f"home {s.n}")
    yield Button("Add", on_click=Counter.add)


def other(s: Counter):
    yield Text(f"other {s.n}")


def app(**kwargs: Any) -> App[Counter]:
    return App(Counter(), pages={"home": home, "other": other}, **kwargs)


@pytest.mark.parametrize("combo", ["Ctrl+K", "ctrl+k", "CTRL + K", "Control+k"])
def test_press_ctrl_k_in_any_spelling(combo: str) -> None:
    t = Tester(app(keys={"Ctrl+K": Counter.add}))
    t.press(combo)
    assert t.state.n == 1


@pytest.mark.parametrize("combo", ["cmd+k", "Cmd+K", "Command+K", "meta+k"])
def test_press_cmd_k_is_meta_k(combo: str) -> None:
    t = Tester(app(keys={"Cmd+K": Counter.add}))
    t.press(combo)
    assert t.state.n == 1


def test_press_orders_the_modifiers_like_the_page() -> None:
    t = Tester(app(keys={"Shift+Ctrl+P": Counter.add}))
    t.press("shift+ctrl+p")
    t.press("ctrl+shift+p")
    assert t.state.n == 2


def fake_native(monkeypatch: pytest.MonkeyPatch) -> list[tuple[App[Any], Any]]:
    shots: list[tuple[App[Any], Any]] = []
    monkeypatch.setattr(
        "ardor.transport.native.run_native", lambda a, **kw: shots.append((a, kw.get("screenshot"))) or a.state
    )
    monkeypatch.setattr("ardor.testing._in_child", lambda run: run())  # the fake run stays in this process
    return shots


def test_page_flag_starts_on_that_page(monkeypatch: pytest.MonkeyPatch) -> None:
    shots = fake_native(monkeypatch)
    monkeypatch.setattr(sys, "argv", ["prog", "--page", "other", "--screenshot", "a.png"])
    a = app()
    a.run()
    assert a.start == "other"
    assert shots[0][1] == "a.png"


def test_page_flag_with_an_unknown_page_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_native(monkeypatch)
    monkeypatch.setattr(sys, "argv", ["prog", "--page", "nope"])
    with pytest.raises(ValueError, match="'nope' is not a page"):
        app().run()


def test_without_the_page_flag_the_first_page_opens(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_native(monkeypatch)
    monkeypatch.setattr(sys, "argv", ["prog"])
    a = app()
    a.run()
    assert a.start == "home"


def test_capture_runs_before_and_photographs_its_state(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    shots = fake_native(monkeypatch)
    original = app()

    def before(t: Tester[Counter]) -> None:
        t.click("Add")
        t.click("Add")
        t.navigate("other")

    out = capture(original, tmp_path / "x.png", before=before, size=(640, 480), theme="dark")
    shot, path = shots[0]
    assert out == tmp_path / "x.png"
    assert path == tmp_path / "x.png"
    assert shot.state.n == 2
    assert shot.start == "other"
    assert (shot.size, shot.theme) == ((640, 480), "dark")
    assert original.state.n == 0  # the caller's app is untouched
    assert original.start == "home"


def test_capture_page_opens_that_page_without_before(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    shots = fake_native(monkeypatch)
    capture(app(), tmp_path / "y.png", page="other")
    assert shots[0][0].start == "other"


class Started(State):
    starts: int = 0

    def start(self) -> None:
        self.starts += 1


def test_capture_with_before_runs_on_start_once(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    shots = fake_native(monkeypatch)
    capture(App(Started(), lambda s: Text(str(s.starts)), on_start=Started.start), tmp_path / "s.png", before=print)
    shot = shots[0][0]
    assert shot.state.starts == 1
    assert shot.on_start is None  # the window does not run it a second time


def test_capture_without_before_leaves_on_start_to_the_window(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    shots = fake_native(monkeypatch)
    capture(App(Started(), lambda s: Text(str(s.starts)), on_start=Started.start), tmp_path / "s.png")
    assert shots[0][0].on_start is not None
    assert shots[0][0].state.starts == 0
