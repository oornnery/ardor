"""CodeEditor: props, events and hooks are validated, effects go to the page without a tree diff, the bundle ships."""

import hashlib
import http.client
import threading
import time
from typing import Any
from urllib.parse import urlsplit

import pytest

from ardor import (
    App,
    CodeCompletion,
    CodeCursor,
    CodeDiagnostic,
    CodeEditor,
    CodeLocation,
    CodePosition,
    Field,
    State,
    code_focus,
    code_goto,
    code_select,
    vendor,
)
from ardor.components.code_editor import (
    COMPLETIONS_MAX,
    DIAGNOSTICS_MAX,
    HOVER_MAX,
    MAX_CODE,
    SELECTED_MAX,
    resolve_language,
)
from ardor.testing import Tester


class Doc(State):
    text: str = "x = 1\n"
    field: Field = Field("a = 1\n")
    saved: str = ""
    cursor: CodeCursor | None = None
    seen: tuple[Any, ...] = ()

    def save(self, text: str) -> None:
        self.saved = text

    def moved(self, cursor: CodeCursor) -> None:
        self.cursor = cursor

    def hover(self, pos: CodePosition) -> Any:
        self.seen = (*self.seen, ("hover", pos))
        return f"word at {pos.line}:{pos.column}"

    def complete(self, pos: CodePosition, prefix: str) -> Any:
        self.seen = (*self.seen, ("complete", pos, prefix))
        return [CodeCompletion(w, detail="word", kind="function") for w in ("print", "pow") if w.startswith(prefix)]

    def define(self, pos: CodePosition) -> Any:
        return CodeLocation(1, 1) if pos.line > 1 else None

    def broken(self, pos: CodePosition) -> Any:
        raise RuntimeError("the handler failed")

    def wrong(self, pos: CodePosition) -> Any:
        return 42

    def goto(self) -> None:
        code_goto("ed", 3, 2)

    def select(self) -> None:
        code_select("ed", 1, 1, 2, 4)

    def focus(self) -> None:
        code_focus("ed")


def make(**kwargs: Any) -> Tester:
    def view(s: Doc):
        yield CodeEditor(Doc.text, key="ed", **kwargs)

    return Tester(App(Doc(), view))


def pages(t: Tester) -> list[dict]:
    return [p[1] for p in t.patches if p[0] == "send"]


def run(t: Tester, fn, *args) -> None:
    t.session.submit(t.session.apply_handler, fn, *args).result()
    t.settle()


# ---------------------------------------------------------------- props


def test_props_reach_the_page_with_their_defaults():
    props = CodeEditor("x", language="app.py", key="k", label="Source").props
    assert props == {
        "value": "x", "language": "python", "readonly": False, "line_numbers": True, "wrap": False, "tab_size": 4,
        "indent_with_tabs": False, "autocomplete": True, "vim": False, "debounce": 300, "label": "Source",
    }  # fmt: skip


@pytest.mark.parametrize(
    "kwargs",
    [
        {"tab_size": 0},
        {"tab_size": 17},
        {"tab_size": True},
        {"debounce": -1},
        {"height": "tall"},
        {"key": ""},
        {"key": True},
        {"language": 5},
        {"value": "x" * (MAX_CODE + 1)},
        {"on_hover": lambda s, p: None},  # a hook needs a key
    ],
)
def test_bad_props_are_refused(kwargs):
    with pytest.raises((ValueError, TypeError)):
        CodeEditor(**kwargs)


def test_text_comes_from_a_field_or_a_value_not_both():
    with pytest.raises(ValueError, match="not both"):
        CodeEditor(Field("a"), value="b")
    assert CodeEditor(value="hi").props["value"] == "hi"


def test_async_hooks_are_refused():
    async def late(state, pos):
        return None

    with pytest.raises(TypeError, match="not async"):
        CodeEditor("x", key="k", on_hover=late)


def test_hooks_and_handlers_are_wired_only_when_given():
    bare = CodeEditor("x", key="k", readonly=True)
    assert bare.events == {}
    full = CodeEditor(
        "x", key="k", on_change=Doc.save, on_save=Doc.save, on_cursor=Doc.moved,
        on_hover=Doc.hover, on_complete=Doc.complete, on_definition=Doc.define,
    )  # fmt: skip
    assert set(full.events) == {"change", "save", "cursor", "hover", "complete", "definition"}


# ---------------------------------------------------------------- language


@pytest.mark.parametrize(
    ("name", "language"),
    [
        ("python", "python"), ("py", "python"), ("app.py", "python"), ("src/App.PY", "python"), (".py", "python"),
        ("a.js", "javascript"), ("a.mjs", "javascript"), ("a.ts", "typescript"), ("a.tsx", "tsx"), ("a.jsx", "jsx"),
        ("data.json", "json"), ("index.html", "html"), ("style.css", "css"), ("README.md", "markdown"),
        ("q.sql", "sql"), ("ci.yml", "yaml"), ("lib.rs", "rust"), ("main.go", "go"), ("x.cc", "cpp"),
        ("toml", "toml"), ("config.toml", "toml"), ("logo.svg", "xml"),("C:\\code\\run.py", "python"), ("RUST", "rust"),
        ("Makefile", None), ("notes.txt", None), ("", None), (None, None), ("unknown", None),
    ],
)  # fmt: skip
def test_language_comes_from_a_name_or_a_file_name(name, language):
    assert resolve_language(name) == language


def test_a_bad_language_is_refused():
    with pytest.raises(ValueError, match="language"):
        resolve_language("x" * 500)


# ---------------------------------------------------------------- diagnostics


def test_diagnostics_go_to_the_page_as_plain_data():
    d = CodeDiagnostic(2, 5, 2, 9, "warning", message="too long", source="lint")
    assert CodeEditor("x", diagnostics=[d]).props["diagnostics"] == [
        {
            "line": 2,
            "column": 5,
            "end_line": 2,
            "end_column": 9,
            "severity": "warning",
            "message": "too long",
            "source": "lint",
        }
    ]
    assert "diagnostics" not in CodeEditor("x").props


@pytest.mark.parametrize(
    "kwargs",
    [
        {"line": 0, "message": "m"},
        {"line": 1, "column": 0, "message": "m"},
        {"line": True, "message": "m"},
        {"line": 1, "end_line": 0, "message": "m"},
        {"line": 1, "severity": "fatal", "message": "m"},
        {"line": 1, "message": ""},
        {"line": 1, "message": "x" * 2000},
        {"line": 1, "message": 5},
    ],
)
def test_bad_diagnostics_are_refused(kwargs):
    with pytest.raises(ValueError, match="CodeDiagnostic"):
        CodeDiagnostic(**kwargs)


def test_diagnostics_must_be_a_list_of_diagnostics_and_are_capped():
    for bad in ("oops", [1], [{"line": 1}]):
        wrong: Any = bad
        with pytest.raises(ValueError, match="diagnostics"):
            CodeEditor("x", diagnostics=wrong)
    many = [CodeDiagnostic(i + 1, message="m") for i in range(DIAGNOSTICS_MAX + 20)]
    assert len(CodeEditor("x", diagnostics=many).props["diagnostics"]) == DIAGNOSTICS_MAX


# ---------------------------------------------------------------- events from the page


def test_change_writes_the_field_and_save_gets_the_text():
    t = make(on_save=Doc.save)
    t.send("ed", "change", "x = 2\n")
    assert t.state.text == "x = 2\n"
    t.send("ed", "save", "x = 3\n")
    assert t.state.saved == "x = 3\n"
    t.close()


def test_a_field_in_the_state_is_written_the_same_way():
    def view(s: Doc):
        yield CodeEditor(s.field, key="ed")

    t = Tester(App(Doc(), view))
    t.send("ed", "change", "a = 2\n")
    assert t.state.field.value == "a = 2\n"
    t.close()


def test_the_echo_patch_carries_the_text_the_page_sent():
    t = make()
    before = len(t.patches)
    t.send("ed", "change", "x = 2\n")
    sets = [p for p in t.patches[before:] if p[0] == "set"]
    assert [p[2:] for p in sets] == [["value", "x = 2\n"]]  # the page compares it with its own text and does nothing
    t.close()


@pytest.mark.parametrize("bad", [5, None, ["a"], "x" * (MAX_CODE + 1)])
def test_a_text_that_is_not_a_string_or_too_long_is_refused(bad):
    t = make(on_save=Doc.save)
    for name in ("change", "save"):
        t.send("ed", name, bad)
    assert t.state.text == "x = 1\n"
    assert t.state.saved == ""
    assert t.toasts
    t.close()


def test_readonly_takes_no_change():
    t = make(readonly=True)
    with pytest.raises(LookupError, match="no event 'change'"):
        t.send("ed", "change", "other")
    assert t.state.text == "x = 1\n"
    t.close()


def test_cursor_arrives_as_a_code_cursor():
    t = make(on_cursor=Doc.moved)
    t.send("ed", "cursor", {"line": 2, "column": 3, "start": 4, "end": 9, "text": "hello"})
    assert t.state.cursor == CodeCursor(2, 3, 4, 9, "hello")
    t.close()


@pytest.mark.parametrize(
    "bad",
    [
        "x", {"line": 0, "column": 1, "start": 0, "end": 0}, {"line": 1, "column": 1, "start": 5, "end": 2},
        {"line": 1, "column": 1, "start": 0, "end": 0, "text": "x" * (SELECTED_MAX + 1)},
        {"line": 1, "column": 1, "start": -1, "end": 0},
    ],
)  # fmt: skip
def test_a_bad_cursor_never_reaches_the_handler(bad):
    t = make(on_cursor=Doc.moved)
    t.send("ed", "cursor", bad)
    assert t.state.cursor is None
    assert t.toasts
    t.close()


# ---------------------------------------------------------------- effects


def test_goto_select_and_focus_are_patches_for_that_key_and_leave_the_tree_alone():
    t = make()
    before = len(t.patches)
    run(t, Doc.goto)
    run(t, Doc.select)
    run(t, Doc.focus)
    new = t.patches[before:]
    assert new == [
        ["send", {"key": "ed", "name": "goto", "data": {"line": 3, "column": 2}}],
        [
            "send",
            {"key": "ed", "name": "select", "data": {"start_line": 1, "start_col": 1, "end_line": 2, "end_col": 4}},
        ],
        ["send", {"key": "ed", "name": "focus", "data": None}],
    ]  # no set, insert or replace
    t.close()


def test_effects_refuse_bad_arguments_and_work_only_in_a_handler():
    t = make()
    bad: Any = "3"
    for call in (lambda s: code_goto("ed", 0), lambda s: code_goto("ed", bad), lambda s: code_goto("", 1),
                 lambda s: code_select("ed", 1, 1, 0, 1), lambda s: code_focus(True)):  # fmt: skip
        run(t, call)
    assert len(t.toasts) == 5
    assert not pages(t)
    t.close()
    with pytest.raises(RuntimeError, match="inside a handler"):
        code_goto("ed", 1)


# ---------------------------------------------------------------- hooks: request and answer


def ask(t: Tester, what: str, req_id: int = 7, **extra: Any) -> None:
    t.send("ed", what, {"id": req_id, "line": 2, "column": 4, **extra})


def answers(t: Tester) -> list[dict]:
    return [p["data"] for p in pages(t) if p["name"] == "answer"]


def hooked() -> Tester:
    return make(on_hover=Doc.hover, on_complete=Doc.complete, on_definition=Doc.define)


def test_hover_is_answered_with_the_request_id_and_the_text():
    t = hooked()
    ask(t, "hover")
    assert answers(t) == [{"id": 7, "what": "hover", "result": "word at 2:4"}]
    assert t.state.seen == (("hover", CodePosition(2, 4)),)
    t.close()


def test_completions_get_the_prefix_and_come_back_as_plain_data():
    t = hooked()
    ask(t, "complete", prefix="pr")
    assert answers(t) == [
        {"id": 7, "what": "complete", "result": [{"label": "print", "detail": "word", "kind": "function"}]}
    ]
    assert t.state.seen == (("complete", CodePosition(2, 4), "pr"),)
    t.close()


def test_definition_answers_a_location_or_none():
    t = hooked()
    ask(t, "definition", 1)
    t.send("ed", "definition", {"id": 2, "line": 1, "column": 1})
    assert answers(t) == [
        {"id": 1, "what": "definition", "result": {"line": 1, "column": 1}},
        {"id": 2, "what": "definition", "result": None},
    ]
    t.close()


def test_answers_touch_the_page_but_not_the_tree():
    t = hooked()
    before = len(t.patches)
    ask(t, "hover")
    assert [p[0] for p in t.patches[before:]] == ["send"]
    t.close()


def test_a_handler_that_raises_answers_nothing_so_the_page_times_out():
    t = make(on_hover=Doc.broken)
    ask(t, "hover")
    assert not answers(t)
    assert t.toasts  # the error was reported, not swallowed
    t.close()


def test_an_answer_of_the_wrong_type_is_an_error_not_a_send():
    t = make(on_hover=Doc.wrong, on_definition=Doc.wrong)
    ask(t, "hover")
    ask(t, "definition")
    assert not answers(t)
    assert len(t.toasts) == 2
    t.close()


def test_big_answers_are_cut_or_refused():
    class Big(State):
        def hover(self, pos: CodePosition) -> str:
            return "x" * (HOVER_MAX + 1)

        def complete(self, pos: CodePosition, prefix: str) -> list[CodeCompletion]:
            return [CodeCompletion(f"w{i}") for i in range(COMPLETIONS_MAX + 50)]

    def view(s: Big):
        yield CodeEditor("x", key="ed", on_hover=Big.hover, on_complete=Big.complete)

    t = Tester(App(Big(), view))
    ask(t, "hover")
    ask(t, "complete", prefix="")
    got = answers(t)
    assert [g["what"] for g in got] == ["complete"]
    assert len(got[0]["result"]) == COMPLETIONS_MAX
    assert t.toasts  # the hover text was too long
    t.close()


@pytest.mark.parametrize(
    "bad",
    [
        {"id": -1, "line": 1, "column": 1},
        {"id": "a", "line": 1, "column": 1},
        {"id": 1, "line": 0, "column": 1},
        {"id": 1, "line": 1, "column": True},
        {"id": 1, "line": 1, "column": 1, "prefix": "x" * 500},
        "hover",
    ],
)
def test_a_bad_request_never_reaches_the_hook(bad):
    t = hooked()
    t.send("ed", "complete", bad)
    assert not answers(t)
    assert not t.state.seen
    assert t.toasts
    t.close()


@pytest.mark.parametrize(
    "bad",
    [
        {"label": ""},
        {"label": "x" * 500},
        {"label": "a", "kind": "banana"},
        {"label": "a", "insert": "x" * 20_000},
        {"label": "a", "detail": 5},
    ],
)
def test_a_bad_completion_is_refused(bad):
    with pytest.raises(ValueError, match="CodeCompletion"):
        CodeCompletion(**bad)


def test_positions_and_locations_count_from_one():
    for cls in (CodePosition, CodeLocation):
        with pytest.raises(ValueError, match=cls.__name__):
            cls(0, 1)
        with pytest.raises(ValueError, match=cls.__name__):
            cls(1, 0)
    assert CodePosition(3) == CodePosition(3, 1)


# ---------------------------------------------------------------- the bundled lib


def test_codemirror_files_are_bundled():
    for name in ("codemirror.js", "LICENSE", "SOURCE.txt"):
        assert (vendor.path("codemirror") / name).is_file()
    assert "codemirror" in vendor.LIBS
    source = (vendor.path("codemirror") / "SOURCE.txt").read_text()
    digest = hashlib.sha256((vendor.path("codemirror") / "codemirror.js").read_bytes()).hexdigest()
    assert digest in source  # the record says which file it is


def test_the_bundle_does_not_reach_the_network_or_run_strings_as_code():
    code = (vendor.path("codemirror") / "codemirror.js").read_text(encoding="utf-8")
    for word in ("fetch(", "XMLHttpRequest", "WebSocket", "eval(", "new Function", "sendBeacon", "importScripts"):
        assert word not in code


@pytest.fixture
def web_base(monkeypatch):
    from ardor.transport import web

    monkeypatch.setenv("ARDOR_NO_BROWSER", "1")
    printed: list[str] = []
    monkeypatch.setattr("builtins.print", lambda *a, **k: printed.append(" ".join(map(str, a))))
    app = App(Doc(), lambda s: iter(()))
    thread = threading.Thread(target=web.run_web, args=(app,), kwargs={"smoke": 2}, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not printed and time.monotonic() < deadline:
        time.sleep(0.01)
    yield printed[0].split(" at ")[1].split("/#")[0]
    thread.join(timeout=5)


def test_web_serves_the_codemirror_bundle_as_javascript(web_base):
    url = urlsplit(web_base)
    conn = http.client.HTTPConnection(url.hostname or "127.0.0.1", url.port, timeout=5)
    conn.request("GET", "/vendor/codemirror/codemirror.js")
    reply = conn.getresponse()
    assert reply.status == 200
    assert "javascript" in reply.getheader("Content-Type", "")
    assert len(reply.read()) > 500_000
    conn.close()
