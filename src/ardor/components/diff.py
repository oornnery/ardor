"""Diff: difference between two texts, computed with `difflib`; the JS only draws.

The code of each line goes to the JS already escaped and syntax-highlighted (`highlight`), as in `Code`.
"""

from __future__ import annotations

import difflib
import re
from typing import Any, Literal

from ..tree import Node
from .markdown import highlight

type DiffMode = Literal["unified", "split"]

# Above this (characters across both versions) the changed span inside a line is not marked: the cost grows fast.
MAX_INTRALINE_CHARS = 10_000
_MAX_INTRALINE_LINE = 200  # lines longer than this also go unmarked (12 of 2 thousand took 4.5 s)
_AUTOJUNK_LINES = 2_000  # above this difflib drops highly repeated lines: without it the cost is quadratic
_HTML_PART = re.compile(r"<[^>]*>|&[#\w]+;|.", re.DOTALL)


def _mark(html: str, spans: list[tuple[int, int]]) -> str:
    """Wrap in `<mark>` the characters (of the text, not the tags) inside `spans`, closing around each tag."""
    out: list[str] = []
    pos = 0
    on = False
    for part in _HTML_PART.findall(html):
        if part.startswith("<"):
            out.append("</mark>" * on + part + "<mark>" * on)  # a tag cannot be cut in the middle of the mark
            continue
        want = any(a <= pos < b for a, b in spans)
        if want != on:
            out.append("<mark>" if want else "</mark>")
            on = want
        out.append(part)
        pos += 1
    out.append("</mark>" * on)
    return "".join(out).replace("<mark></mark>", "")


def _changed(old: str, new: str) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """The spans that differ between two lines, as positions in each one's text."""
    matcher = difflib.SequenceMatcher(None, old, new, autojunk=False)
    left, right = [], []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag != "equal":
            left.append((i1, i2))
            right.append((j1, j2))
    return left, right


def _line(kind: str, text: str, lang: str, a: int | None, b: int | None, spans=None) -> dict[str, Any]:
    html = highlight(text, lang)
    return {"k": kind, "a": a, "b": b, "h": _mark(html, spans) if spans else html}


def _replace(old: list[str], new: list[str], i: int, j: int, lang: str, intra: bool) -> list[dict[str, Any]]:
    """Replaced block: removals then additions; paired lines (1st with 1st...) get the span mark."""
    dels, adds = [], []
    for n in range(max(len(old), len(new))):
        spans = ([], [])
        if intra and n < len(old) and n < len(new) and max(len(old[n]), len(new[n])) <= _MAX_INTRALINE_LINE:
            spans = _changed(old[n], new[n])
        if n < len(old):
            dels.append(_line("del", old[n], lang, i + n + 1, None, spans[0]))
        if n < len(new):
            adds.append(_line("add", new[n], lang, None, j + n + 1, spans[1]))
    return dels + adds


def _fold(rows: list[dict[str, Any]], start: int, stop: int) -> dict[str, Any]:
    return {"k": "fold", "n": stop - start, "rows": rows[start:stop]}


def _collapse(rows: list[dict[str, Any]], context: int) -> list[dict[str, Any]]:
    """Replace with a fold (`fold`) each run of equal lines beyond `context` next to the changes."""
    out: list[dict[str, Any]] = []
    n = len(rows)
    i = 0
    while i < n:
        if rows[i]["k"] != "ctx":
            out.append(rows[i])
            i += 1
            continue
        j = i
        while j < n and rows[j]["k"] == "ctx":
            j += 1
        head = 0 if i == 0 else context  # what stays visible before the previous change and after it
        tail = 0 if j == n else context
        if j - i > head + tail:
            out += [*rows[i : i + head], _fold(rows, i + head, j - tail), *rows[j - tail : j]]
        else:
            out += rows[i:j]
        i = j
    return out


def _hidden_change(before: str, after: str) -> str | None:
    """What changed when the lines are equal but the text is not: `splitlines` does not see the line ending."""
    if before == after or before.splitlines() != after.splitlines():
        return None
    if before.replace("\r\n", "\n") != after.replace("\r\n", "\n"):
        return "Only the line break at the end of the file changed"
    return "Only the line endings changed (CRLF and LF)"


def diff_rows(before: str, after: str, lang: str = "", context: int = 3) -> list[dict[str, Any]]:
    """The diff lines: `ctx`, `del`, `add` and `fold` (with the equal lines hidden in `rows`)."""
    old, new = before.splitlines(), after.splitlines()
    intra = len(before) + len(after) <= MAX_INTRALINE_CHARS
    rows: list[dict[str, Any]] = []
    junk = len(old) + len(new) > _AUTOJUNK_LINES
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, old, new, autojunk=junk).get_opcodes():
        if tag == "equal":
            rows += [_line("ctx", old[i1 + n], lang, i1 + n + 1, j1 + n + 1) for n in range(i2 - i1)]
        else:
            rows += _replace(old[i1:i2], new[j1:j2], i1, j1, lang, intra)
    return _collapse(rows, context)


class Diff(Node):
    """Difference between `before` and `after` (text or code), with line numbers of both versions.

    - `language`: syntax highlight language (those of `Code`).
    - `filename`: name shown in the header, next to `+n −m` and the button that copies the new text.
    - `mode`: "unified" (default, one column) or "split" (before and after side by side).
    - `context`: equal lines kept around each change; the rest becomes "N equal lines" and opens on click.
    - `wrap`: wrap long lines instead of scrolling horizontally.

    Texts above `MAX_INTRALINE_CHARS` do not get the changed-span mark inside the line. When only the line
    endings changed (CRLF and LF, or the break at end of file), the header says so.
    """

    kind = "diff"

    def __init__(
        self,
        before: str = "",
        after: str = "",
        *,
        language: str = "",
        filename: str = "",
        mode: DiffMode = "unified",
        context: int = 3,
        wrap: bool = False,
        **props: Any,
    ) -> None:
        if mode not in ("unified", "split"):
            raise ValueError(f"Diff: mode must be 'unified' or 'split', got {mode!r}")
        if isinstance(context, bool) or not isinstance(context, int) or context < 0:
            raise ValueError(f"Diff: context must be an integer >= 0, got {context!r}")
        rows = diff_rows(before, after, language, context)
        flat = [r for row in rows for r in (row["rows"] if row["k"] == "fold" else [row])]
        super().__init__(
            rows=rows,
            mode=mode,
            wrap=bool(wrap),
            filename=filename or None,
            added=sum(r["k"] == "add" for r in flat),
            removed=sum(r["k"] == "del" for r in flat),
            copy=after,
            note=_hidden_change(before, after),
            **props,
        )
