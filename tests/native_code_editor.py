"""Native scenario for `CodeEditor`: CodeMirror in the real window, the bridge and Python together (native_driver)."""

from __future__ import annotations

import time
from typing import Any

from ardor import (
    App,
    Button,
    CodeCompletion,
    CodeCursor,
    CodeDiagnostic,
    CodeEditor,
    CodeLocation,
    CodePosition,
    State,
    Text,
    code_goto,
)

START = "def f(x):\n    return x\n"
VIEW = "document.querySelector('[data-key=ed]')._cm.view"
SLOW_MS = 1500  # CODE_HOOK_MS in the page


class CodeDoc(State):
    text: str = START
    saved: str = ""
    cursor: str = ""
    lang: str = "python"
    marked: bool = False
    asked: str = ""
    fail: bool = False

    def set_text(self, text: str) -> None:
        self.text = text

    def save(self, text: str) -> None:
        self.saved = text

    def moved(self, cursor: CodeCursor) -> None:
        self.cursor = f"{cursor.line}:{cursor.column}:{cursor.selected_text}"

    def go(self) -> None:
        code_goto("ed", 2, 5)

    def mark(self) -> None:
        self.marked = True

    def switch(self, lang: str) -> None:
        self.lang = lang

    def fail_next(self) -> None:
        self.fail = True

    def hover(self, pos: CodePosition) -> str:
        return f"at {pos.line}:{pos.column}"

    def complete(self, pos: CodePosition, prefix: str) -> list[CodeCompletion]:
        self.asked = prefix
        words = ("print", "property", "pow")
        return [CodeCompletion(w, detail="builtin", kind="function") for w in words if w.startswith(prefix)]

    def define(self, pos: CodePosition) -> CodeLocation:
        if self.fail:
            raise RuntimeError("the handler failed on purpose")
        return CodeLocation(1, 5)


def code_view(s: CodeDoc):
    yield Button("go", on_click=CodeDoc.go, key="go")
    yield Button("mark", on_click=CodeDoc.mark, key="mark")
    yield Button("plain", on_click=CodeDoc.switch, value="", key="plain")
    yield Button("json", on_click=CodeDoc.switch, value="json", key="json")
    yield Button("fail", on_click=CodeDoc.fail_next, key="fail")
    yield Text(s.text, key="echo")
    yield Text(s.saved, key="saved")
    yield Text(s.cursor, key="cursor")
    yield Text(s.asked, key="asked")
    marks = (CodeDiagnostic(2, 5, 2, 11, "warning", message="a return", source="demo"),) if s.marked else ()
    yield CodeEditor(
        s.text,
        key="ed",
        language=s.lang,
        on_change=CodeDoc.set_text,
        on_save=CodeDoc.save,
        on_cursor=CodeDoc.moved,
        diagnostics=marks,
        on_hover=CodeDoc.hover,
        on_complete=CodeDoc.complete,
        on_definition=CodeDoc.define,
        height="14rem",
        debounce=100,
    )


def code_editor_app() -> App[Any]:
    return App(CodeDoc(), code_view)


def key_js(key: str, code: int, ctrl: bool = False) -> str:
    return (
        f"{VIEW}.contentDOM.dispatchEvent(new KeyboardEvent('keydown', "
        f"{{key: '{key}', keyCode: {code}, ctrlKey: {str(ctrl).lower()}, bubbles: true, cancelable: true}}))"
    )


def doc_js() -> str:
    return f"{VIEW}.state.doc.toString()"


def type_js(text: str, at: str = "doc.length") -> str:
    return (
        f"(() => {{ const v = {VIEW}; const doc = v.state.doc; "
        f"v.dispatch({{changes: {{from: {at}, insert: {text!r}}}, selection: {{anchor: {at} + {len(text)}}}, "
        f"userEvent: 'input.type'}}); }})()"
    )


def code_editor(page: Any) -> dict[str, Any]:
    """The text reads back and types through dispatch; the echo keeps caret and undo; Ctrl+S saves; goto, marks,
    language, theme, completion, hover and definition work; a failing hook times out and typing goes on."""
    page.until(f"!!document.querySelector('[data-key=ed]')?._cm && {doc_js()} === {START!r}")
    page.js(type_js("# note\n"))
    page.until("document.querySelector('[data-key=echo]').textContent === " + repr(START + "# note\n"))
    page.js(f"{VIEW}.dispatch({{selection: {{anchor: 0}}}})")  # caret to the start, then wait for any late echo
    time.sleep(0.4)
    head = page.js(f"{VIEW}.state.selection.main.head")
    assert head == 0, f"the echo moved the caret to {head}"
    page.js(key_js("z", 90, ctrl=True))  # undo: the echo did not reset the history
    page.until(f"{doc_js()} === {START!r}")
    page.until("document.querySelector('[data-key=echo]').textContent === " + repr(START))
    page.js(type_js("x = 1\n"))
    page.js(key_js("s", 83, ctrl=True))
    page.until("document.querySelector('[data-key=saved]').textContent === " + repr(START + "x = 1\n"))
    page.click("[data-key=go]")
    page.until(f"{VIEW}.state.selection.main.head === {VIEW}.state.doc.line(2).from + 4")
    assert page.js(f"{VIEW}.hasFocus"), "code_goto should focus the editor"
    page.until("document.querySelector('[data-key=cursor]').textContent.startsWith('2:5:')")
    page.click("[data-key=mark]")
    page.until("document.querySelectorAll('[data-key=ed] .cm-lintRange').length > 0")
    page.until("document.querySelectorAll('[data-key=ed] .cm-lint-marker').length > 0")
    page.until(
        f"{VIEW}.state.doc.length > 0 && document.querySelectorAll('[data-key=ed] .cm-content span[class]').length > 0"
    )
    page.click("[data-key=plain]")  # plain text: no highlighted spans
    page.until(
        "document.querySelectorAll('[data-key=ed] .cm-content span[class]:not(.cm-lintRange):not(.cm-lintRange *)')"
        ".length === 0"
    )
    page.click("[data-key=json]")
    page.until("document.querySelectorAll('[data-key=ed] .cm-content span[class]').length > 0")
    assert page.js(doc_js()) == START + "x = 1\n", "a language switch must keep the text"
    light = page.js("getComputedStyle(document.querySelector('[data-key=ed] .cm-editor')).backgroundColor")
    page.js("UI.setTheme('dark')")
    page.until(
        "getComputedStyle(document.querySelector('[data-key=ed] .cm-editor')).backgroundColor !== " + repr(light)
    )
    assert page.js(f"{VIEW}.state.facet(ArdorCM.EditorView.darkTheme)"), "the dark flag should follow the theme"
    page.js("UI.setTheme('light')")
    # hover: the pointer rests on a word and Python's text shows in a tooltip, as text
    page.js(
        f"(() => {{ const v = {VIEW}; const c = v.coordsAtPos(5); v.contentDOM.dispatchEvent(new MouseEvent("
        "'mousemove', {clientX: c.left + 2, clientY: (c.top + c.bottom) / 2, bubbles: true})); })()"
    )
    page.until("document.querySelector('.cm-tooltip-hover .ui-code-hover')?.textContent.startsWith('at 1:')")
    # completion: typing "pr" asks Python for suggestions
    page.js(type_js("p", at="doc.length"))
    page.js(type_js("r", at="doc.length"))
    page.until("document.querySelector('[data-key=asked]').textContent === 'pr'")
    page.until("document.querySelectorAll('.cm-tooltip-autocomplete li').length === 2")
    labels = page.js(
        "[...document.querySelectorAll('.cm-tooltip-autocomplete li .cm-completionLabel')].map(e => e.textContent)"
    )
    assert labels == ["print", "property"], f"unexpected completions {labels}"
    # definition (F12) moves the caret to the place Python gave
    page.js(f"{VIEW}.dispatch({{selection: {{anchor: {VIEW}.state.doc.length}}}})")
    page.js(key_js("F12", 123))
    page.until(f"{VIEW}.state.selection.main.head === 4")
    # a hook that fails: the page gives up after its timeout and the editor stays usable
    page.click("[data-key=fail]")
    page.js(key_js("F12", 123))
    time.sleep((SLOW_MS + 300) / 1000)
    page.js(type_js("!", at="0"))
    page.until(f"{doc_js()}.startsWith('!')")
    return {"doc_chars": page.js(f"{VIEW}.state.doc.length")}
