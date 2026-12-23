"""`LanguageServers`: which servers a file gets, and their answers joined. The "installed" programs are links to the
fake server."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import pytest

from ardor import App, CodeDiagnostic, CodeEditor, LanguageServers, State, Text, installed_servers, known_servers
from ardor.components.code_editor import LANGUAGES, resolve_language
from ardor.lsp.known import KNOWN
from ardor.testing import Tester

FAKE = Path(__file__).with_name("fake_server.py")


class Doc(State):
    text: str = "bad\n"
    use: tuple[str, ...] | None = None
    path: str = "main.py"
    problems: tuple[CodeDiagnostic, ...] = ()
    renders: int = 0


def wait_for(check, seconds=10.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if found := check():
            return found
        time.sleep(0.02)
    raise AssertionError("timed out")


@pytest.fixture
def path_with(tmp_path, monkeypatch):
    """Makes the PATH hold only the named programs, each one the fake server."""
    if os.name == "nt":
        pytest.skip("the fake programs are shell scripts")

    def install(*names: str) -> None:
        folder = tmp_path / "bin"
        folder.mkdir(exist_ok=True)
        for name in names:
            program = folder / name
            program.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{FAKE}"\n')
            program.chmod(0o755)
        monkeypatch.setenv("PATH", str(folder))

    return install


def editor(servers: LanguageServers) -> tuple[App, Tester]:
    def view(s: Doc):
        yield CodeEditor(
            Doc.text, key="main", language=s.path, **servers.hooks(s.path, s.text, Doc.problems, use=s.use)
        )

        yield Text(",".join(servers.running(s.path)), key="running")

    app = App(Doc(), view)
    servers.app = app
    return app, Tester(app)


def test_every_known_server_is_for_a_language_of_the_editor_and_named_once():
    assert {language for server in KNOWN for language in server.languages} <= set(LANGUAGES)
    assert len({server.name for server in KNOWN}) == len(KNOWN)


def test_known_servers_takes_a_language_or_a_file_name():
    assert known_servers("app.py") == known_servers("python")
    assert known_servers("notes.txt") == ()


@pytest.mark.parametrize(
    ("name", "language"),
    [("CMakeLists.txt", "cmake"), ("src/Dockerfile", "dockerfile"), ("nginx.conf", "nginx"), ("app.conf", "ini"),
     ("run.SH", "shell"), ("Main.kt", "kotlin"), (".env", "ini"), ("notes.txt", None)],
)  # fmt: skip
def test_file_names_of_the_new_languages(name, language):
    assert resolve_language(name) == language


def test_the_default_is_the_first_language_server_and_every_linter(path_with):
    path_with("pyright-langserver", "pylsp", "ruff")
    assert [s.name for s in installed_servers("python")] == ["pyright", "pylsp", "ruff"]
    servers = LanguageServers()
    assert servers.names("main.py") == ("pyright", "ruff")
    assert servers.names("main.py", ("pylsp", "ty", "nonsense")) == ("pylsp",)
    assert servers.names("main.py", ()) == ()


def test_problems_of_all_servers_are_joined_and_a_server_left_out_takes_its_own_away(path_with):
    path_with("ty", "ruff")
    servers = LanguageServers()
    app, t = editor(servers)
    try:
        wait_for(lambda: (t.settle(), len(t.state.problems) == 2)[1])
        assert servers.running("main.py") == ("ty", "ruff")
        app.post(lambda s: setattr(s, "use", ("ruff",)))
        wait_for(lambda: (t.settle(), len(t.state.problems) == 1)[1])
        assert list(servers._servers) == ["ruff"]
        assert "on_complete" not in servers.hooks("main.py", "bad\n", use=("ruff",))  # a linter: the editor suggests
        app.post(lambda s: setattr(s, "use", ()))
        wait_for(lambda: (t.settle(), not t.state.problems)[1])
        assert servers._servers == {}
    finally:
        t.close()
        servers.close()


def test_without_an_installed_server_the_editor_gets_no_hook(path_with):
    path_with()
    servers = LanguageServers()
    assert servers.hooks("main.py", "x") == {}
    servers.close()


def marks(t: Tester) -> int:
    t.settle()
    return len(t.find("main").props.get("diagnostics", ()))


def running(t: Tester) -> str:
    t.settle()
    return t.find("running").props["text"]


def test_a_clean_file_shows_that_its_server_runs(path_with):
    path_with("ruff")
    servers = LanguageServers()
    app, t = editor(servers)
    try:
        app.post(lambda s: setattr(s, "text", "fine\n"))
        wait_for(lambda: running(t) == "ruff")
        assert marks(t) == 0
    finally:
        t.close()
        servers.close()


def test_a_file_opened_again_gets_its_marks_although_the_field_did_not_change(path_with):
    path_with("ruff")
    servers = LanguageServers()
    app, t = editor(servers)
    try:
        wait_for(lambda: marks(t) == 1)
        app.post(lambda s: servers.close_document("main.py"))
        app.post(lambda s: setattr(s, "renders", 1))  # builds the view again, which opens the file again
        t.settle()
        wait_for(lambda: servers.running("main.py"))
        wait_for(lambda: marks(t) == 1)
    finally:
        t.close()
        servers.close()


def test_a_server_that_dies_takes_its_marks_away(path_with):
    path_with("ty")
    servers = LanguageServers()
    _app, t = editor(servers)
    try:
        wait_for(lambda: marks(t) == 1)
        rpc = servers._servers["ty"]._rpc
        assert rpc is not None
        assert rpc.proc is not None
        rpc.proc.kill()
        wait_for(lambda: marks(t) == 0)
        wait_for(lambda: running(t) == "")
        assert t.state.problems == ()
    finally:
        t.close()
        servers.close()


def test_two_spellings_of_a_path_are_one_file(path_with):
    path_with("ruff")
    servers = LanguageServers()
    servers.hooks("main.py", "bad")
    servers.hooks("./main.py", "bad")
    servers.close_document("main.py")
    servers.close_document("./main.py")
    assert servers._servers == {}
