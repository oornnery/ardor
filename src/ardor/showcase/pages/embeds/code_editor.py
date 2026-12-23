"""The CodeEditor page."""

from __future__ import annotations

from ardor import Alert, Button, CodeEditor, Column, Number, Row, Select, Switch, Text, ToggleGroup, installed_servers

from ...components import demo, page
from ...registry import docs
from .code_editor_demo import LSP_FILE, SERVER, problems, server_status, servers
from .code_samples import LANGUAGES, SAMPLES
from .state import EmbedsState


def editor_main(s):
    e = s.embeds
    label, file, _sample = SAMPLES[e.language]
    hooks = servers().hooks(file, e.source, EmbedsState.lsp_found, use=e.lsp_picked if e.lsp else ())
    with Row(gap=4, align="center", wrap=True):
        yield Select(e.language, LANGUAGES, on_change=EmbedsState.use_language, size="sm")
        yield Switch(EmbedsState.readonly, "Read only")
        yield Switch(EmbedsState.wrap, "Wrap")
        yield Switch(EmbedsState.numbers, "Line numbers")
        yield Switch(EmbedsState.autocomplete, "Autocomplete")
        yield Switch(EmbedsState.vim, "Vim keys")
        yield Switch(e.lsp, "Language server", on_change=EmbedsState.use_lsp)
    if e.lsp:
        with Row(gap=3, align="end", wrap=True):
            if found := installed_servers(file):
                options = [(known.name, f"{known.name} (lint)" if known.lint else known.name) for known in found]
                yield ToggleGroup(EmbedsState.lsp_picked, options, multi=True, label="Servers of this machine")
            yield Text(server_status(e.language, e.lsp_picked, len(hooks["diagnostics"])), muted=True, size="sm")
    yield CodeEditor(
        EmbedsState.source,
        key="code-main",
        language=e.language,
        readonly=e.readonly,
        wrap=e.wrap,
        line_numbers=e.numbers,
        autocomplete=e.autocomplete,
        vim=e.vim,
        on_cursor=EmbedsState.moved,
        on_save=EmbedsState.saved,
        height="18rem",
        label=f"{label} source",
        **hooks,
    )
    yield Text(f"{len(e.source)} characters, {e.source.count(chr(10)) + 1} lines. {e.where}.", muted=True, size="sm")


def editor_marks(s):
    found = problems(s.embeds.lint_text)
    yield CodeEditor(
        EmbedsState.lint_text,
        key="lint",
        language="python",
        diagnostics=found,
        height="12rem",
        label="Code with problems",
    )
    with Row(gap=2, align="end"):
        yield Number(EmbedsState.goto_line, min=1, label="Go to line")
        yield Button("Go", variant="outline", on_click=EmbedsState.go)
    with Column(gap=1):
        for d in found:
            yield Button(
                f"Line {d.line}: {d.message}", variant="ghost", size="sm", on_click=EmbedsState.jump, value=d.line
            )


def editor_smart(s):
    yield CodeEditor(
        EmbedsState.smart_text,
        key="smart",
        language="python",
        on_hover=EmbedsState.hover_word,
        on_complete=EmbedsState.complete_word,
        on_definition=EmbedsState.define_word,
        height="14rem",
        label="Code with hints",
    )


def editor_lsp(s):
    e = s.embeds
    if SERVER is None:
        yield Alert("ruff is not installed", "This demo runs `ruff server`; install ruff to see it.", tone="warning")
        return
    yield CodeEditor(
        EmbedsState.lsp_text,
        key="lsp",
        language="python",
        height="10rem",
        label="Code checked by ruff",
        **SERVER.hooks(LSP_FILE, e.lsp_text, EmbedsState.lsp_problems),
    )
    count = len(e.lsp_problems)
    state = f"ruff server: {count} problem{'s' * (count != 1)}." if SERVER.running else "Starting ruff server..."
    yield Text(state, muted=True, size="sm")


@docs("embeds", "CodeEditor")
def code_editor(s):
    yield page(
        "CodeEditor",
        "A code editor on CodeMirror 6 (it ships in the package and loads only when one appears): syntax colors for "
        "40 languages, search, undo, suggestions, Vim keys, marks for problems and, if you ask for them, hover, "
        "completion and go to definition answered by the app or by a language server.",
        demo(
            editor_main,
            "Editor",
            "The text lives in the state; it goes to Python a moment after typing stops. Ctrl+S calls `on_save`, "
            "Tab indents (Esc then Tab leaves the editor). Every option changes without losing the text or the caret. "
            "`LanguageServers` starts the language server and the linters it finds on the machine for the language.",
            width=44,
        ),
        demo(
            editor_marks,
            "Problems and go to",
            "A small linter in Python flags long lines, `print(` and `TODO`; the list gives `CodeDiagnostic`s. "
            "`code_goto(key, line)` moves the caret and scrolls.",
            width=44,
        ),
        demo(
            editor_smart,
            "Hover, completion and definition",
            "Rest the mouse on a name for its definition, type for suggestions (Ctrl+Space asks without typing), "
            "Ctrl+click or F12 on a name to jump to where it is defined. A word index made in Python answers.",
            width=44,
        ),
        demo(
            editor_lsp,
            "Language server",
            '`LanguageServer(["ruff", "server"])` behind the hooks: ruff checks the text as you type and its '
            "diagnostics come back on another thread, through `app.post`. The process stops when you leave the page.",
            width=44,
        ),
        also=(
            "CodeDiagnostic",
            "CodeCursor",
            "CodePosition",
            "CodeCompletion",
            "CodeLocation",
            "code_goto",
            "code_select",
            "code_focus",
            "LanguageServer",
            "LanguageServers",
            "installed_servers",
            "known_servers",
        ),
        props={
            "target": "The text: a field (two-way) or use `value` with `on_change`.",
            "value": "The text, when there is no field.",
            "on_change": "Handler `(state, text)`; replaces the field write.",
            "language": "A name (`python`, `ts`, `yml`...) or a file name (`app.py`); unknown means plain text.",
            "readonly": "Shows the text and takes no edit.",
            "line_numbers": "Numbers in the gutter.",
            "wrap": "Wrap long lines.",
            "tab_size": "Width of a tab and of one indent step, 1 to 16.",
            "indent_with_tabs": "Tab inserts a tab character, not spaces.",
            "autocomplete": "Suggestions from `on_complete`, or from the language and the text; on by default.",
            "vim": "Vim keys, with the mode at the bottom; `:w` saves.",
            "height": "Box height: `18rem`, `300`... (`24rem` by default).",
            "placeholder": "Hint shown while the text is empty.",
            "debounce": "Milliseconds after typing stops before the text goes to Python.",
            "key": "Names the editor for `code_goto`, `code_select`, `code_focus`; needed with a hook.",
            "on_save": "Handler `(state, text)` for Ctrl/Cmd+S.",
            "on_cursor": "Handler `(state, CodeCursor)` when the caret or selection moves.",
            "diagnostics": "`CodeDiagnostic`s to mark: squiggles, gutter markers and tooltips.",
            "on_hover": "Handler `(state, CodePosition) -> str | None`: text for a tooltip.",
            "on_complete": "Handler `(state, CodePosition, prefix) -> list[CodeCompletion]`.",
            "on_definition": "Handler `(state, CodePosition) -> CodeLocation | None` on Ctrl/Cmd+click or F12.",
            "label": "Description for screen readers.",
        },
    )
