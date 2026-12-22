"""`LanguageServer` against a fake server (tests/lsp/fake_server.py): the real client, a real process, no pyright."""

from __future__ import annotations

import os
import shutil
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from ardor import App, CodeCompletion, CodeDiagnostic, CodeEditor, CodeLocation, CodePosition, LanguageServer, State
from ardor.lsp import rpc
from ardor.testing import Tester

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="the server starts with posix_spawnp")

FAKE = str(Path(__file__).with_name("fake_server.py"))
WAIT_S = 5.0


def wait_for(check: Callable[[], Any]) -> Any:
    deadline = time.monotonic() + WAIT_S
    while not (found := check()):
        if time.monotonic() > deadline:
            raise TimeoutError("nothing came")
        time.sleep(0.02)
    return found


class Doc(State):
    text: str = 'name = "😀"; bad\n'
    problems: tuple[CodeDiagnostic, ...] = ()


def start(mode: str = "normal", tmp: Path | None = None) -> tuple[LanguageServer, Tester[Doc]]:
    lsp = LanguageServer([sys.executable, FAKE, mode], root=tmp or Path.cwd())

    def view(s: Doc):
        yield CodeEditor(Doc.text, key="main", language="py", **lsp.hooks("main.py", s.text, Doc.problems))

    app = App(Doc(), view)
    lsp.app = app
    t = Tester(app)
    wait_for(lambda: lsp.running)
    return lsp, t


def problems(t: Tester[Doc]) -> tuple[CodeDiagnostic, ...]:
    t.settle()
    return t.state.problems


def test_diagnostics_reach_the_state_through_the_session_with_utf16_columns(tmp_path):
    lsp, t = start(tmp=tmp_path)
    try:
        found = wait_for(lambda: problems(t))
        # `name = "😀"; ` is 12 code points and 13 UTF-16 units: the editor counts units too, so `bad` starts at 14
        assert found == (CodeDiagnostic(1, 14, 1, 17, "warning", message="bad word (B1)", source="fake"),)
        assert t.find("main").props["diagnostics"][0]["column"] == 14
        t.type("main", "ok\n")
        wait_for(lambda: problems(t) == ())  # full sync: the new text went and the marks went away
    finally:
        t.close()
        lsp.close()


def test_hover_completion_and_definition_map_to_the_editor_shapes(tmp_path):
    lsp, t = start(tmp=tmp_path)
    try:
        hover = lsp.hover("main.py", CodePosition(1, 13))
        assert hover == "def thing()\n<b>at 0:12</b>"  # fences gone, HTML kept as text; column 13 -> character 12
        assert lsp.complete("main.py", CodePosition(1, 1)) == [
            CodeCompletion("print", detail="builtin", kind="function"),
            CodeCompletion("Path", insert="Path()", kind="class"),
            CodeCompletion("snip"),  # a snippet types its label; the item without a label is skipped
        ]
        assert lsp.definition("main.py", CodePosition(1, 1)) == ("main.py", CodeLocation(3, 5))
        assert lsp.definition("main.py", CodePosition(2, 1)) == ("/elsewhere/other.py", CodeLocation(3, 5))
    finally:
        t.close()
        lsp.close()


def test_the_hooks_answer_the_page(tmp_path):
    lsp, t = start(tmp=tmp_path)
    try:
        t.send("main", "definition", {"id": 1, "line": 1, "column": 1})
        t.send("main", "definition", {"id": 2, "line": 2, "column": 1})  # another file: no jump
        t.send("main", "complete", {"id": 3, "line": 1, "column": 1, "prefix": ""})
        sent = {
            p["data"]["id"]: p["data"]["result"]
            for patch in t.patches
            for p in patch
            if isinstance(p, dict) and p.get("name") == "answer"
        }
        assert sent[1] == {"line": 3, "column": 5}
        assert sent[2] is None
        assert [item["label"] for item in sent[3]] == ["print", "Path", "snip"]
    finally:
        t.close()
        lsp.close()


def test_a_server_that_dies_mid_request_answers_nothing_and_the_app_goes_on(tmp_path):
    lsp, t = start("die", tmp_path)
    try:
        began = time.monotonic()
        assert lsp.complete("main.py", CodePosition(1, 1)) == []
        assert time.monotonic() - began < lsp.timeout  # the waiting request is woken, not timed out
        wait_for(lambda: not lsp.running)
        assert lsp.hover("main.py", CodePosition(1, 1)) is None
        t.type("main", "more")  # a change to a dead server is dropped
        assert t.state.text == "more"
    finally:
        t.close()
        lsp.close()
    assert lsp._rpc is None


def test_a_missing_binary_is_logged_and_the_hooks_answer_nothing(caplog, tmp_path):
    lsp = LanguageServer([str(tmp_path / "no-such-server")])
    t = Tester(App(Doc(), lambda s: CodeEditor(Doc.text, key="main", **lsp.hooks("a.py", s.text, Doc.problems))))
    try:
        assert "did not start" in caplog.text
        assert not lsp.running
        assert lsp.complete("a.py", CodePosition(1, 1)) == []
        t.type("main", "x")  # no second try, no error
        assert caplog.text.count("did not start") == 1
    finally:
        t.close()
        lsp.close()


def test_oversized_and_malformed_frames_are_dropped_and_reading_goes_on(monkeypatch, caplog, tmp_path):
    monkeypatch.setattr(rpc, "MESSAGE_MAX", 1_000)
    lsp, t = start("garbage", tmp_path)
    try:
        assert wait_for(lambda: problems(t))[0].message == "bad word (B1)"
        assert "5000 bytes was dropped" in caplog.text
        assert "not JSON" in caplog.text
        assert "without Content-Length" in caplog.text
    finally:
        t.close()
        lsp.close()


def test_close_stops_the_process_and_a_later_render_starts_another(tmp_path):
    lsp, t = start(tmp=tmp_path)
    try:
        first = lsp._rpc
        assert first is not None
        pid = first.pid
        lsp.close()
        with pytest.raises(ChildProcessError):
            os.waitpid(pid, 0)  # reaped: gone
        t.type("main", "bad again")
        wait_for(lambda: lsp.running)
        assert lsp._rpc is not first
    finally:
        t.close()
        lsp.close()


def test_command_must_be_an_argv_list():
    with pytest.raises(ValueError, match="argv"):
        LanguageServer("ruff server")  # one text would need a shell to split


@pytest.mark.skipif(shutil.which("ruff") is None, reason="ruff is not installed")
def test_ruff_server_sends_diagnostics(tmp_path):
    lsp = LanguageServer([shutil.which("ruff") or "ruff", "server"], root=tmp_path)

    class Py(State):
        text: str = "import os\n"
        problems: tuple[CodeDiagnostic, ...] = ()

    app = App(Py(), lambda s: CodeEditor(Py.text, key="py", **lsp.hooks("demo.py", s.text, Py.problems)))
    lsp.app = app
    t = Tester(app)
    try:
        found = wait_for(lambda: (t.settle(), t.state.problems)[1])
        assert found[0].line == 1
        assert "F401" in found[0].message
    finally:
        t.close()
        lsp.close()


@pytest.mark.skipif(shutil.which("ruff") is None, reason="ruff is not installed")
def test_the_showcase_ruff_demo_stops_when_the_page_is_left():
    from ardor.showcase.app import build_app
    from ardor.showcase.pages.embeds.code_editor_demo import SERVER

    assert SERVER is not None
    t = Tester(build_app())
    try:
        t.navigate("code-editor")
        wait_for(lambda: (t.settle(), t.state.embeds.lsp_problems)[1])  # `import os` unused, `nam` undefined
        t.navigate("button")
        assert SERVER._rpc is None
    finally:
        t.close()
        SERVER.close()
