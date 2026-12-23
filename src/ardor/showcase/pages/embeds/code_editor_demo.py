"""Sample text and the small pieces of "intelligence" behind the CodeEditor demos: a fake linter, a word index,
the servers of this machine behind `LanguageServers` and `ruff server` behind a `LanguageServer`."""

from __future__ import annotations

import re
import shutil
import tempfile
from functools import cache
from typing import Any

from ardor import (
    App,
    CodeCompletion,
    CodeDiagnostic,
    CodeLocation,
    CodePosition,
    LanguageServer,
    LanguageServers,
    current_page,
    known_servers,
)

from .code_samples import SAMPLES

LINT_SAMPLE = """def report(items):
    # TODO: sort the items
    print("starting the report of every item we know about, with a very long line of text")
    for item in items:
        print(item)
    return len(items)
"""
SMART_SAMPLE = """class Cart:
    items = []

    def add(self, item):
        self.items.append(item)

    def total(self):
        return sum(item.price for item in self.items)


cart = Cart()
cart.add(item)
cart.total()
"""
LSP_SAMPLE = """import os
import sys


def greet(name):
    print("hello", nam)
"""
LSP_PAGE = "code-editor"
LSP_FILE = "ardor_demo.py"
RUFF = shutil.which("ruff")
SERVER = LanguageServer([RUFF, "server"], root=tempfile.gettempdir()) if RUFF else None
LINE_LIMIT = 80
_WORD = re.compile(r"[A-Za-z_]\w*")
_DEF = re.compile(r"^\s*(def|class)\s+(\w+)|^(\w+)\s*=", re.MULTILINE)


def problems(text: str) -> tuple[CodeDiagnostic, ...]:
    """A tiny linter: lines over 80 characters, `print(` and `TODO`."""
    found = []
    for number, line in enumerate(text.split("\n"), start=1):
        if len(line) > LINE_LIMIT:
            found.append(
                CodeDiagnostic(
                    number,
                    LINE_LIMIT + 1,
                    number,
                    len(line) + 1,
                    "error",
                    message=f"Line is {len(line)} characters long, the limit is {LINE_LIMIT}.",
                    source="demo-lint",
                )
            )
        if (at := line.find("print(")) >= 0:
            found.append(
                CodeDiagnostic(
                    number, at + 1, number, at + 7, "warning", message="Use logging, not print.", source="demo-lint"
                )
            )
        if (at := line.find("TODO")) >= 0:
            found.append(
                CodeDiagnostic(number, at + 1, number, at + 5, "info", message="A note to do.", source="demo-lint")
            )
    return tuple(found)


def word_at(text: str, pos: CodePosition) -> str | None:
    """The identifier under (line, column), or None."""
    lines = text.split("\n")
    if pos.line > len(lines):
        return None
    for match in _WORD.finditer(lines[pos.line - 1]):
        if match.start() < pos.column <= match.end():
            return match.group()
    return None


def definitions(text: str) -> dict[str, tuple[int, str]]:
    """Name -> (line, kind) of each `def`, `class` and `name =` (the first one wins)."""
    found: dict[str, tuple[int, str]] = {}
    for match in _DEF.finditer(text):
        word, kind = (match[2], "function" if match[1] == "def" else "class") if match[2] else (match[3], "variable")
        found.setdefault(word, (text.count("\n", 0, match.start()) + 1, kind))
    return found


def hover(text: str, pos: CodePosition) -> str | None:
    word = word_at(text, pos)
    known = definitions(text).get(word or "")
    if word is None or known is None:
        return None
    uses = len(re.findall(rf"\b{re.escape(word)}\b", text))
    return f"{word}: {known[1]} defined on line {known[0]}, {uses} uses"


def complete(text: str, prefix: str) -> list[CodeCompletion]:
    known = definitions(text)
    words = sorted({w for w in _WORD.findall(text) if w.startswith(prefix) and w != prefix and len(w) > 2})
    return [
        CodeCompletion(w, detail=known[w][1] if w in known else "word", kind=known[w][1] if w in known else "text")
        for w in words
    ]


def definition(text: str, pos: CodePosition) -> CodeLocation | None:
    known = definitions(text).get(word_at(text, pos) or "")
    return CodeLocation(known[0], 1) if known else None


@cache
def workspace() -> tempfile.TemporaryDirectory[str]:
    """An empty folder for the servers of the first demo, so they read no file of the user; removed on exit."""
    return tempfile.TemporaryDirectory(prefix="ardor-demo-")


@cache
def servers() -> LanguageServers:
    return LanguageServers(root=workspace().name)


def server_status(language: str, picked: tuple[str, ...], count: int) -> str:
    """The line under the first demo while its language server switch is on."""
    label, file, _text = SAMPLES[language]
    if not (known := known_servers(file)):
        return f"ardor knows no language server for {label}."
    if not servers().names(file):
        return f"No server for {label} on this machine. ardor looks for {', '.join(s.name for s in known)}."
    if not picked:
        return "No server picked."
    if len(servers().running(file)) < len(picked):
        return f"Starting {', '.join(picked)}..."
    return f"{', '.join(picked)}: {count} problem{'s' * (count != 1)}."


def bind_server(app: App[Any]) -> None:
    """The showcase builds its `App` once; the servers need it to post the diagnostics."""
    servers().app = app
    if SERVER is not None:
        SERVER.app = app


def follow_page() -> None:
    """Runs with the layout on every render: the server processes live only while the CodeEditor page is open (a later
    visit starts others)."""
    if current_page() != LSP_PAGE:
        stop_server()


def stop_server() -> None:
    servers().close()
    if SERVER is not None:
        SERVER.close()
