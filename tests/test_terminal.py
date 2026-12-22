"""Terminal: props and events are validated, output goes to the page without a tree diff and is kept for a replay."""

import threading
import time
import urllib.request
from typing import Any

import pytest

from ardor import App, State, Terminal, terminal_clear, terminal_focus, terminal_write, vendor
from ardor.terminals import BUFFER_MAX, KEYS_MAX
from ardor.testing import Tester


class Shell(State):
    typed: str = ""
    size: tuple[int, int] = (0, 0)

    def write(self) -> None:
        terminal_write("t", "hello\r\n")

    def write_bytes(self, data: bytes) -> None:
        terminal_write("t", data)

    def clear(self) -> None:
        terminal_clear("t")

    def focus(self) -> None:
        terminal_focus("t")

    def got(self, data: str) -> None:
        self.typed += data

    def resized(self, cols: int, rows: int) -> None:
        self.size = (cols, rows)


def make() -> Tester:
    def view(s: Shell):
        yield Terminal("t", on_input=Shell.got, on_resize=Shell.resized, height="12rem")

    return Tester(App(Shell(), view))


def terms(t: Tester) -> list[dict]:
    return [p[1] for p in t.patches if p[0] == "send"]


def text(t: Tester, *acts: str) -> str:
    return "".join(p["data"] for p in terms(t) if p["name"] in (acts or ("write", "replay")))


def run(t: Tester, fn, *args) -> None:
    t.session.submit(t.session.apply_handler, fn, *args).result()
    t.settle()


def test_terminal_rejects_bad_props():
    for bad in (
        {"key": ""},
        {"key": 1},
        {"key": "k", "rows": 0},
        {"key": "k", "cols": 1},
        {"key": "k", "font_size": True},
    ):
        kwargs: dict[str, Any] = bad
        with pytest.raises(ValueError, match="Terminal"):
            Terminal(**kwargs)
    with pytest.raises(ValueError, match="scrollback"):
        Terminal("k", scrollback=-1)
    node = Terminal("k", rows=24, cols=80, readonly=True, label="Shell")
    assert node.key == "k"
    assert node.props == {
        "rows": 24, "cols": 80, "font_size": 13, "scrollback": 5000, "cursor_blink": True,
        "readonly": True, "label": "Shell",
    }  # fmt: skip


def test_input_and_resize_events_reach_the_handlers():
    t = make()
    t.send("t", "input", "ls\r")
    t.send("t", "resize", [120, 30])
    assert t.state.typed == "ls\r"
    assert t.state.size == (120, 30)
    t.close()


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("input", 5),
        ("input", "x" * 20_000),
        ("input", "\ud800"),  # a lone surrogate cannot become UTF-8
        ("resize", [1, 24]),
        ("resize", [80, 0]),
        ("resize", [80, 5000]),
        ("resize", [True, 24]),
        ("resize", "80x24"),
        ("resize", [80]),
    ],
)
def test_bad_page_events_never_reach_the_handler(name, data):
    t = make()
    t.send("t", name, data)
    assert t.state.typed == ""
    assert t.state.size == (0, 0)
    assert t.toasts  # the error was reported, not swallowed
    t.close()


def test_write_goes_to_the_page_without_touching_the_tree():
    t = make()
    before = len(t.patches)
    run(t, Shell.write)
    new = t.patches[before:]
    assert new == [["send", {"key": "t", "name": "write", "data": "hello\r\n"}]]  # no set/insert/replace patch
    t.close()


def test_write_decodes_bytes_as_utf8_with_replacement_and_keeps_split_characters():
    t = make()
    raw = "é→😀".encode()
    for i in range(len(raw)):  # one byte per write: every multi-byte character is split
        run(t, Shell.write_bytes, raw[i : i + 1])
    assert text(t, "write") == "é→😀"
    run(t, Shell.write_bytes, b"a\xffb")
    assert text(t, "write").endswith("a�b")
    t.close()


def test_write_rejects_other_types_and_bad_keys():
    t = make()
    not_text: Any = 5
    run(t, lambda s: terminal_write("t", not_text))
    run(t, lambda s: terminal_write("", "x"))
    assert len(t.toasts) == 2  # each bad call became an app error
    assert not terms(t)
    t.close()


def test_output_is_kept_and_replayed_when_the_terminal_is_rebuilt():
    t = make()
    run(t, Shell.write)
    run(t, Shell.write)
    t.send("t", "ready")  # a new terminal with the same key appears (page change, moved doc)
    replay = [p for p in terms(t) if p["name"] == "replay"]
    assert [p["data"] for p in replay] == ["hello\r\nhello\r\n"]
    t.close()


def test_output_written_before_the_terminal_exists_is_replayed_and_does_not_raise():
    t = make()
    run(
        t, lambda s: terminal_write("other", "hello\r\n")
    )  # nothing on screen has this key: the page ignores it, Python keeps it
    assert t.session.terminals._buffers["other"].text() == "hello\r\n"
    t.close()


def test_replay_keeps_only_the_last_buffer_max_characters():
    t = make()
    line = "0123456789" * 100  # 1000 characters
    for i in range(BUFFER_MAX // 1000 + 50):
        run(t, lambda s, i=i: terminal_write("t", f"{i:06d}" + line))
    t.send("t", "ready")
    sent = terms(t)
    replay = "".join(p["data"] for p in sent[next(i for i, p in enumerate(sent) if p["name"] == "replay") :])
    assert len(replay) == BUFFER_MAX
    assert replay.endswith(f"{BUFFER_MAX // 1000 + 49:06d}" + line)
    t.close()


def test_clear_empties_the_page_and_the_kept_output():
    t = make()
    run(t, Shell.write)
    run(t, Shell.clear)
    assert terms(t)[-1] == {"key": "t", "name": "clear", "data": ""}
    t.send("t", "ready")
    assert not [p for p in terms(t) if p["name"] == "replay"]
    t.close()


def test_focus_is_a_patch_for_that_key():
    t = make()
    run(t, Shell.focus)
    assert terms(t) == [{"key": "t", "name": "focus", "data": ""}]
    t.close()


def test_a_big_write_goes_to_the_page_in_pieces():
    t = make()
    run(t, lambda s: terminal_write("t", "x" * 200_000))
    sizes = [len(p["data"]) for p in terms(t)]
    assert sum(sizes) == 200_000
    assert max(sizes) <= 65_536
    t.close()


def test_too_many_terminals_is_an_error_not_a_leak():
    t = make()
    for i in range(KEYS_MAX):
        run(t, lambda s, i=i: terminal_write(f"k{i}", "x"))
    with pytest.raises(ValueError, match="more than"):
        run(t, lambda s: terminal_write("one-more", "x"))
    run(t, lambda s: terminal_clear("k0"))  # clearing frees the slot
    run(t, lambda s: terminal_write("one-more", "x"))
    t.close()


def test_effects_only_work_inside_a_handler():
    with pytest.raises(RuntimeError, match="inside a handler"):
        terminal_write("t", "x")


# ---------------------------------------------------------------- the bundled lib


def test_xterm_files_are_bundled():
    for name in ("xterm.js", "xterm.css", "addon-fit.js", "LICENSE", "SOURCE.txt"):
        assert (vendor.path("xterm") / name).is_file()
    assert "xterm" in vendor.LIBS


@pytest.fixture
def web_host(monkeypatch):
    from ardor.transport import web

    monkeypatch.setenv("ARDOR_NO_BROWSER", "1")
    printed: list[str] = []
    monkeypatch.setattr("builtins.print", lambda *a, **k: printed.append(" ".join(map(str, a))))
    app = App(Shell(), lambda s: iter(()))
    thread = threading.Thread(target=web.run_web, args=(app,), kwargs={"smoke": 3}, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not printed and time.monotonic() < deadline:
        time.sleep(0.01)
    yield printed[0].split(" at ")[1].split("/#")[0].removeprefix("http://")
    thread.join(timeout=5)


def test_web_serves_xterm_with_the_right_content_types(web_host):
    wanted = {
        "xterm.js": "javascript",
        "addon-fit.js": "javascript",
        "xterm.css": "text/css",
    }
    for name, kind in wanted.items():
        with urllib.request.urlopen(f"http://{web_host}/vendor/xterm/{name}", timeout=3) as r:
            assert kind in r.headers["Content-Type"]
            assert len(r.read()) > 1000
