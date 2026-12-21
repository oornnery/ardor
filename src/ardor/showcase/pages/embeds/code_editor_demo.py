"""Sample text and the small pieces of "intelligence" behind the CodeEditor demos: a fake linter and a word index."""

from __future__ import annotations

import re

from ardor import CodeCompletion, CodeDiagnostic, CodeLocation, CodePosition

LANGUAGES = (
    ("python", "Python"),
    ("javascript", "JavaScript"),
    ("json", "JSON"),
    ("sql", "SQL"),
    ("", "Plain text"),
)
SOURCE = '''from dataclasses import dataclass


@dataclass
class Order:
    id: int
    total: float


def total_of(orders: list[Order]) -> float:
    """Sum of the totals."""
    return sum(order.total for order in orders)


orders = [Order(1, 9.5), Order(2, 20.0)]
print(f"Total: {total_of(orders):.2f}")
'''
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
