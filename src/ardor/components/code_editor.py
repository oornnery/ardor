"""`CodeEditor`: a code editor on CodeMirror 6, bundled in the package (`libs/codemirror/`) and loaded when it shows."""

from __future__ import annotations

import inspect
import posixpath
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from functools import wraps
from types import MethodType
from typing import Any

from ..effects.page import PAGE_KEY_MAX, send
from ..l10n import pick
from ..tree import Node, bind
from ._validate import Handler, _clean_handler
from .form import _debounce
from .groups import _css_length

__all__ = [
    "MAX_CODE",
    "CodeCompletion",
    "CodeCursor",
    "CodeDiagnostic",
    "CodeEditor",
    "CodeLocation",
    "CodePosition",
    "code_focus",
    "code_goto",
    "code_select",
    "resolve_language",
]
MAX_CODE = 2_000_000  # characters of the text
DIAGNOSTICS_MAX = 500  # the editor shows the first ones
COMPLETIONS_MAX = 200
HOVER_MAX = 4_000
SELECTED_MAX = 10_000  # characters of `CodeCursor.selected_text`
MESSAGE_MAX = 1_000
LABEL_MAX = 200
INSERT_MAX = 10_000
PREFIX_MAX = 200
LINE_MAX = 10_000_000
REQUEST_ID_MAX = 2**31
TAB_RANGE = (1, 16)
SEVERITIES = ("error", "warning", "info", "hint")
KINDS = ("function", "method", "class", "variable", "property", "keyword", "constant", "type", "text", "namespace")
LANGUAGES = (
    "python", "javascript", "typescript", "jsx", "tsx", "json", "html", "css", "markdown", "sql", "yaml", "rust",
    "go", "cpp", "xml", "toml", "java", "php", "scss", "csharp", "kotlin", "scala", "dart", "swift", "groovy", "shell",
    "powershell", "dockerfile", "lua", "ruby", "perl", "r", "julia", "haskell", "clojure", "cmake", "protobuf", "nginx",
    "ini", "diff",
)  # fmt: skip
# file extension or short name -> language of the bundle
ALIASES = {
    "py": "python", "pyi": "python", "pyw": "python",
    "js": "javascript", "mjs": "javascript", "cjs": "javascript", "ts": "typescript", "mts": "typescript",
    "cts": "typescript", "jsonc": "json", "htm": "html", "xhtml": "html", "md": "markdown", "mdx": "markdown",
    "yml": "yaml", "rs": "rust", "c": "cpp", "h": "cpp", "cc": "cpp", "cxx": "cpp", "hpp": "cpp", "hh": "cpp",
    "svg": "xml", "xsd": "xml", "plist": "xml", "golang": "go", "cs": "csharp", "c#": "csharp", "kt": "kotlin",
    "kts": "kotlin", "sc": "scala", "gradle": "groovy", "jenkinsfile": "groovy", "sh": "shell", "bash": "shell",
    "zsh": "shell", "bashrc": "shell", "zshrc": "shell", "profile": "shell", "ps1": "powershell", "psm1": "powershell",
    "docker": "dockerfile", "containerfile": "dockerfile", "rb": "ruby", "gemfile": "ruby", "rakefile": "ruby",
    "pl": "perl", "pm": "perl", "jl": "julia", "hs": "haskell", "clj": "clojure", "cljs": "clojure", "edn": "clojure",
    "proto": "protobuf", "cfg": "ini", "conf": "ini", "env": "ini", "properties": "ini", "editorconfig": "ini",
    "patch": "diff",
}  # fmt: skip


FILE_NAMES = {"cmakelists.txt": "cmake", "nginx.conf": "nginx"}  # where the extension says something else


def resolve_language(name: Any) -> str | None:
    """The bundled language for a name (`"python"`, `"py"`) or a file name (`"app.py"`); `None` is plain text."""
    if name is None or name == "":
        return None
    if not isinstance(name, str) or len(name) > PAGE_KEY_MAX:
        raise ValueError(f"CodeEditor: language must be a name or a file name, got {name!r}")
    base = posixpath.basename(name.replace("\\", "/")).lower()
    if base in FILE_NAMES:
        return FILE_NAMES[base]
    ext = base.rpartition(".")[2]
    if ext in LANGUAGES:
        return ext
    return ALIASES.get(ext)


def _int_from(value: Any, what: str, low: int, high: int, who: str = "CodeEditor") -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f"{who}: {what} must be an integer from {low} to {high}, got {value!r}")
    return value


def _text(value: Any, what: str, limit: int, who: str) -> str:
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError(f"{who}: {what} must be a text of up to {limit} characters")
    return value


def clean_code(data: Any) -> str:
    """The text if it is a string of up to `MAX_CODE` characters; `ValueError` otherwise."""
    if not isinstance(data, str):
        raise ValueError("text expected")
    if len(data) > MAX_CODE:
        raise ValueError(f"CodeEditor: the text is limited to {MAX_CODE} characters")
    return data


# ---------------------------------------------------------------- what the hooks receive and return


@dataclass(frozen=True, slots=True)
class CodePosition:
    """A place in the text: `line` and `column` count from 1."""

    line: int
    column: int = 1

    def __post_init__(self) -> None:
        _int_from(self.line, "line", 1, LINE_MAX, "CodePosition")
        _int_from(self.column, "column", 1, LINE_MAX, "CodePosition")


@dataclass(frozen=True, slots=True)
class CodeLocation:
    """Where `on_definition` sends the caret: `line` and `column` count from 1."""

    line: int
    column: int = 1

    def __post_init__(self) -> None:
        _int_from(self.line, "line", 1, LINE_MAX, "CodeLocation")
        _int_from(self.column, "column", 1, LINE_MAX, "CodeLocation")


@dataclass(frozen=True, slots=True)
class CodeCursor:
    """What `on_cursor` gets: the caret (`line`, `column` from 1), the selection as character offsets in the text
    (`selection_start` <= `selection_end`, equal when nothing is selected) and the selected text (cut to
    `SELECTED_MAX` characters)."""

    line: int
    column: int
    selection_start: int
    selection_end: int
    selected_text: str = ""


@dataclass(frozen=True, slots=True)
class CodeCompletion:
    """One suggestion of `on_complete`: `label` is shown and, without `insert`, typed; `detail` is a short note on
    the right; `kind` is one of `KINDS` and picks the icon."""

    label: str
    detail: str | None = None
    insert: str | None = None
    kind: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.label, str) or not 0 < len(self.label) <= LABEL_MAX:
            raise ValueError(f"CodeCompletion: label must be a text of 1 to {LABEL_MAX} characters")
        if self.detail is not None:
            _text(self.detail, "detail", LABEL_MAX, "CodeCompletion")
        if self.insert is not None:
            _text(self.insert, "insert", INSERT_MAX, "CodeCompletion")
        if self.kind is not None and self.kind not in KINDS:
            raise ValueError(f"CodeCompletion: kind must be one of {', '.join(KINDS)}, got {self.kind!r}")


@dataclass(frozen=True, slots=True)
class CodeDiagnostic:
    """A problem to mark in the text: a squiggle from (`line`, `column`) to (`end_line`, `end_column`) (without an
    end, up to the end of the line), a gutter marker and a tooltip with `message`. `severity` is one of
    `SEVERITIES`. Lines and columns count from 1."""

    line: int
    column: int = 1
    end_line: int | None = None
    end_column: int | None = None
    severity: str = "error"
    message: str = field(kw_only=True)
    source: str | None = None

    def __post_init__(self) -> None:
        _int_from(self.line, "line", 1, LINE_MAX, "CodeDiagnostic")
        _int_from(self.column, "column", 1, LINE_MAX, "CodeDiagnostic")
        for name in ("end_line", "end_column"):
            if getattr(self, name) is not None:
                _int_from(getattr(self, name), name, 1, LINE_MAX, "CodeDiagnostic")
        if self.severity not in SEVERITIES:
            raise ValueError(f"CodeDiagnostic: severity must be one of {', '.join(SEVERITIES)}, got {self.severity!r}")
        if not isinstance(self.message, str) or not 0 < len(self.message) <= MESSAGE_MAX:
            raise ValueError(f"CodeDiagnostic: message must be a text of 1 to {MESSAGE_MAX} characters")
        if self.source is not None:
            _text(self.source, "source", LABEL_MAX, "CodeDiagnostic")

    def to_json(self) -> dict[str, Any]:
        return {k: v for k, v in {
            "line": self.line, "column": self.column, "end_line": self.end_line, "end_column": self.end_column,
            "severity": self.severity, "message": self.message, "source": self.source,
        }.items() if v is not None}  # fmt: skip


def _diagnostics(items: Any) -> list[dict[str, Any]]:
    if isinstance(items, (str, bytes)) or not isinstance(items, Sequence):
        raise ValueError("CodeEditor: diagnostics must be a list or tuple of CodeDiagnostic")
    if not all(isinstance(item, CodeDiagnostic) for item in items):
        raise ValueError("CodeEditor: diagnostics must hold only CodeDiagnostic")
    return [item.to_json() for item in items[:DIAGNOSTICS_MAX]]


# ---------------------------------------------------------------- events from the page


def _cursor(data: Any) -> CodeCursor:
    """The page's `{line, column, start, end, text}` as a `CodeCursor`."""
    if not isinstance(data, dict):
        raise ValueError("CodeEditor: cursor must be a dict")
    start = _int_from(data.get("start"), "start", 0, MAX_CODE)
    end = _int_from(data.get("end"), "end", start, MAX_CODE)
    return CodeCursor(
        line=_int_from(data.get("line"), "line", 1, LINE_MAX),
        column=_int_from(data.get("column"), "column", 1, LINE_MAX),
        selection_start=start,
        selection_end=end,
        selected_text=_text(data.get("text", ""), "text", SELECTED_MAX, "CodeEditor"),
    )


def _request(data: Any) -> tuple[int, CodePosition, str]:
    """A hover, completion or definition request of the page: `(id, position, prefix)`."""
    if not isinstance(data, dict):
        raise ValueError("CodeEditor: request must be a dict")
    return (
        _int_from(data.get("id"), "id", 0, REQUEST_ID_MAX),
        CodePosition(data.get("line"), data.get("column")),
        _text(data.get("prefix", ""), "prefix", PREFIX_MAX, "CodeEditor"),
    )


def _hover_answer(result: Any) -> str | None:
    if result is None or result == "":
        return None
    return _text(result, "the hover text", HOVER_MAX, "on_hover")


def _complete_answer(result: Any) -> list[dict[str, Any]]:
    if result is None:
        return []
    items = list(result)[:COMPLETIONS_MAX]
    if not all(isinstance(item, CodeCompletion) for item in items):
        raise ValueError("on_complete must return a list of CodeCompletion")
    return [
        {k: v for k, v in (("label", i.label), ("detail", i.detail), ("insert", i.insert), ("kind", i.kind)) if v}
        for i in items
    ]


def _definition_answer(result: Any) -> dict[str, int] | None:
    if result is None:
        return None
    if not isinstance(result, CodeLocation):
        raise ValueError("on_definition must return a CodeLocation or None")
    return {"line": result.line, "column": result.column}


def _answering(fn: Callable[..., Any], key: str | int, what: str, convert: Callable[[Any], Any]) -> Callable[..., Any]:
    """The handler of a hook: runs `fn`, then answers the page's request with `send` (no `State`, no tree diff).
    A handler that raises answers nothing: the page gives up after its timeout."""
    if inspect.iscoroutinefunction(fn):
        raise TypeError(f"CodeEditor: on_{what} must be a plain function, not async")
    func = getattr(fn, "__func__", fn)  # the session calls the function on the state it finds, as for any handler

    @wraps(func)
    def call(state: Any, request: tuple[int, CodePosition, str]) -> None:
        req_id, position, prefix = request
        args = (position, prefix) if what == "complete" else (position,)
        result = convert(func(state, *args))
        send(key, "answer", {"id": req_id, "what": what, "result": result})

    instance = getattr(fn, "__self__", None)  # `doc.hover`: a bound method keeps its instance (a list item)
    return call if instance is None else MethodType(call, instance)


def _page_key(key: Any) -> str | int:
    if isinstance(key, bool) or not isinstance(key, (str, int)) or key == "" or len(str(key)) > PAGE_KEY_MAX:
        raise ValueError(f"CodeEditor: key must be a text or number of up to {PAGE_KEY_MAX} characters, got {key!r}")
    return key


# ---------------------------------------------------------------- effects


def code_goto(key: str | int, line: int, column: int = 1) -> None:
    """Move the caret of the `CodeEditor(key=...)` to `line`, `column` (from 1; past the end goes to the end),
    scroll it into view and focus the editor. Straight to the page, no `State`: only works inside a handler."""
    send(
        _page_key(key),
        "goto",
        {
            "line": _int_from(line, "line", 1, LINE_MAX, "code_goto"),
            "column": _int_from(column, "column", 1, LINE_MAX, "code_goto"),
        },
    )


def code_select(key: str | int, start_line: int, start_col: int, end_line: int, end_col: int) -> None:
    """Select from (`start_line`, `start_col`) to (`end_line`, `end_col`) in the `CodeEditor(key=...)`, scroll to
    it and focus the editor."""
    values = (start_line, start_col, end_line, end_col)
    names = ("start_line", "start_col", "end_line", "end_col")
    data = {n: _int_from(v, n, 1, LINE_MAX, "code_select") for n, v in zip(names, values, strict=True)}
    send(_page_key(key), "select", data)


def code_focus(key: str | int) -> None:
    """Give the keyboard focus to the `CodeEditor(key=...)`."""
    send(_page_key(key), "focus")


class CodeEditor(Node):
    """Code editor on CodeMirror 6: `CodeEditor(Doc.text, language="app.py", key="main", on_save=Doc.save)`.

    The text is `target` (a field, two-way) or `value` with `on_change(state, text)`. It goes to Python `debounce` ms
    after typing stops (up to `MAX_CODE` characters; longer is refused). What Python sends back is compared with the
    editor first: the same text changes nothing, so the caret and the undo history stay; a different one replaces
    only the part that differs, in one step, and keeps the selection where it can.

    - `language`: one of the 40 `LANGUAGES` (`"python"`, `"typescript"`, `"shell"`, `"dockerfile"`...), a short name
      (`"py"`, `"ts"`, `"yml"`) or a file name (`"app.py"`); anything else is plain text. Changing it keeps the editor,
      the text and the caret.
    - `readonly`, `line_numbers`, `wrap` (long lines wrap), `tab_size`, `indent_with_tabs` (Tab inserts a tab
      character), `height` (px or a CSS length; default 24rem), `placeholder`, `label` (the accessible name).
    - `autocomplete`: suggestions while typing and on Ctrl+Space. They come from `on_complete` when there is one, else
      from the language (keywords, names in scope, tags) or the words of the text. `False` turns both off.
    - `vim`: Vim keys, with the mode shown at the bottom. `:w` saves like Ctrl/Cmd+S. In normal and
      visual mode Tab leaves the editor.
    - `key`: names the editor for `code_goto`, `code_select` and `code_focus`; needed with a hook.
    - `on_save(state, text)`: Ctrl/Cmd+S (the pending change goes first, so the state is current).
    - `on_cursor(state, CodeCursor)`: the caret or selection moved (a short pause after the last move).
    - `diagnostics`: `CodeDiagnostic`s to mark (the first `DIAGNOSTICS_MAX`), with gutter markers and tooltips.
    - `on_hover(state, CodePosition) -> str | None`: plain text for a tooltip over the word the mouse rests on.
    - `on_complete(state, CodePosition, prefix) -> list[CodeCompletion]`: the suggestions while typing and on
      Ctrl+Space; `prefix` is the word before the caret.
    - `on_definition(state, CodePosition) -> CodeLocation | None`: Ctrl/Cmd+click or F12; the caret goes to the
      place returned (this document only). To open another file, navigate in the handler and return `None`.

    A pending change goes to Python before the question, without waiting for `debounce`, so a hook reads the text
    its position is about.
    A hook runs in the app's handler queue and its answer goes back through `send`; the page waits 1.5 seconds
    and then gives up on a slow one, so typing never waits, and an answer that arrives late is dropped. A hook
    must be a plain function (not async) and must not raise: an error is reported like any handler error. A bound
    method of an item (`doc.hover`) runs on that item, as `item.toggle` does elsewhere.

    Keys: the usual editor keys, Ctrl+F search, Ctrl+Z undo, Tab indents and Shift+Tab outdents. Tab is taken by
    the editor, so to leave it with the keyboard press Esc and then Tab within two seconds (CodeMirror's escape
    for keyboard users; Ctrl+M turns Tab into a focus key until pressed again).
    While the editor has the focus, `App(keys=...)` and Ctrl+K do not fire for the keys the editor uses;
    combinations it does not use reach the app. The text is never put in the page as HTML.
    """

    kind = "code-editor"

    def __init__(
        self,
        target: Any = None,
        *,
        value: str | None = None,
        on_change: Handler | None = None,
        language: str | None = None,
        readonly: bool = False,
        line_numbers: bool = True,
        wrap: bool = False,
        tab_size: int = 4,
        indent_with_tabs: bool = False,
        autocomplete: bool = True,
        vim: bool = False,
        height: float | str | None = None,
        placeholder: str | None = None,
        debounce: int = 300,
        key: str | int | None = None,
        on_save: Handler | None = None,
        on_cursor: Handler | None = None,
        diagnostics: Sequence[CodeDiagnostic] = (),
        on_hover: Callable[..., Any] | None = None,
        on_complete: Callable[..., Any] | None = None,
        on_definition: Callable[..., Any] | None = None,
        label: str | None = None,
        **props: Any,
    ) -> None:
        if target is not None and value is not None:
            raise ValueError("CodeEditor: use target or value, not both")
        text, setter = bind(target if target is not None else value or "", kind="CodeEditor")
        hooks = {"hover": on_hover, "complete": on_complete, "definition": on_definition}
        if any(hooks.values()) and key is None:
            raise ValueError("CodeEditor: a hook (on_hover, on_complete, on_definition) needs key=")
        super().__init__(
            key=None if key is None else _page_key(key),
            value=clean_code(text),
            language=resolve_language(language),
            readonly=bool(readonly),
            line_numbers=bool(line_numbers),
            wrap=bool(wrap),
            tab_size=_int_from(tab_size, "tab_size", *TAB_RANGE),
            indent_with_tabs=bool(indent_with_tabs),
            autocomplete=bool(autocomplete),
            vim=bool(vim),
            height=_css_length(height, "CodeEditor: height"),
            placeholder=placeholder,
            debounce=_debounce(debounce),
            diagnostics=_diagnostics(diagnostics) or None,
            label=str(pick(label, "code_editor.label")),
            **props,
        )
        if not readonly:
            self.on("change", on_change or _clean_handler(clean_code, setter), clean=clean_code)
        self.on("save", on_save, clean=clean_code)
        self.on("cursor", on_cursor, clean=_cursor)
        converts = {"hover": _hover_answer, "complete": _complete_answer, "definition": _definition_answer}
        for what, fn in hooks.items():
            if fn is not None and self.key is not None:
                self.on(what, _answering(fn, self.key, what, converts[what]), clean=_request)
