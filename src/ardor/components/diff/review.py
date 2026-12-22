"""Diff review: the hunks, accept and reject, comments on lines, and `apply_hunks` for the outcome.

A hunk is a run of changed lines, numbered from 0 in file order; changes at most `HUNK_GAP` equal lines apart are
one hunk, as in a unified diff. Its indexes are the same in the component, in its events and in `apply_hunks`.
"""

from __future__ import annotations

import difflib
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any, Literal, NamedTuple

from ..markdown import render_markdown

AUTOJUNK_LINES = 2_000  # above this difflib drops highly repeated lines: without it the cost is quadratic
HUNK_GAP = 3  # equal lines between two changes that still make one hunk
SIDES = ("old", "new")
DECISIONS = ("accepted", "rejected")

type Side = Literal["old", "new"]
type Decision = Literal["accepted", "rejected"]


class DiffHunk(NamedTuple):
    """A block of changes. Starts are 1-based file lines; with 0 lines the start is the line before (0 at the top)."""

    index: int
    old_start: int
    old_lines: int
    new_start: int
    new_lines: int


class DiffLine(NamedTuple):
    """A line of the old or the new text: `line` is the 1-based file line."""

    side: Side
    line: int


@dataclass(frozen=True, slots=True)
class DiffComment:
    """A comment under a line. `text` is escaped, or Markdown (the lib's sanitised one) with `markdown=True`."""

    side: Side
    line: int
    text: str
    author: str | None = None
    time: str | None = None
    markdown: bool = False


def changes(old: list[str], new: list[str]) -> list[tuple[Any, int, int, int, int]]:
    """The `difflib` opcodes of two lists of lines: the one source of the diff, the hunks and `apply_hunks`."""
    junk = len(old) + len(new) > AUTOJUNK_LINES
    return difflib.SequenceMatcher(None, old, new, autojunk=junk).get_opcodes()


def hunk_ids(steps: list[tuple[Any, int, int, int, int]]) -> list[int | None]:
    """The hunk of each opcode: None for equal lines outside a hunk; a short equal run between two changes joins."""
    out: list[int | None] = []
    hunk = -1
    for n, (tag, i1, i2, _, _) in enumerate(steps):
        inner = tag == "equal" and 0 < n < len(steps) - 1 and i2 - i1 <= HUNK_GAP
        if tag != "equal" and not (n and out[-1] is not None):
            hunk += 1
        out.append(hunk if tag != "equal" or inner else None)
    return out


def hunks_of(old: list[str], new: list[str]) -> list[DiffHunk]:
    steps = changes(old, new)
    spans: dict[int, list[int]] = {}
    for (_, i1, i2, j1, j2), hunk in zip(steps, hunk_ids(steps), strict=True):
        if hunk is not None:
            first = spans.setdefault(hunk, [i1, i2, j1, j2])
            first[1], first[3] = i2, j2
    return [DiffHunk(n, i1 + (i2 > i1), i2 - i1, j1 + (j2 > j1), j2 - j1) for n, (i1, i2, j1, j2) in spans.items()]


def header(hunk: DiffHunk) -> str:
    return f"@@ -{hunk.old_start},{hunk.old_lines} +{hunk.new_start},{hunk.new_lines} @@"


def _index(value: Any, size: int, what: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value < size:
        raise ValueError(f"Diff: {what} must be an integer from 0 to {size - 1}, got {value!r}")
    return value


def hunk_event(hunks: list[DiffHunk]) -> Callable[[Any], DiffHunk]:
    """Checks the hunk number the page sent and gives the hunk Python holds."""
    return lambda data: hunks[_index(data, len(hunks), "hunk")]


def line_event(old_lines: int, new_lines: int) -> Callable[[Any], DiffLine]:
    """Checks the side and line the page sent against the two texts."""

    def clean(data: Any) -> DiffLine:
        if not isinstance(data, (list, tuple)) or len(data) != 2 or data[0] not in SIDES:
            raise ValueError(f"Diff: a line is [side, line], got {data!r}")
        side, line = data
        size = old_lines if side == "old" else new_lines
        if isinstance(line, bool) or not isinstance(line, int) or not 1 <= line <= size:
            raise ValueError(f"Diff: the {side} text has no line {line!r}")
        return DiffLine(side, line)

    return clean


def decisions(resolved: Mapping[int, str] | Iterable[tuple[int, str]], count: int) -> dict[int, str]:
    out = dict(resolved)
    for index, state in out.items():
        _index(index, count, "resolved hunk")
        if state not in DECISIONS:
            raise ValueError(f"Diff: a hunk is 'accepted' or 'rejected', got {state!r}")
    return out


def threads(comments: Iterable[DiffComment], old_lines: int, new_lines: int) -> dict[tuple[str, int], list[dict]]:
    """The comments by (side, line), as what the page draws; a line that does not exist raises."""
    out: dict[tuple[str, int], list[dict]] = {}
    for c in comments:
        line_event(old_lines, new_lines)([c.side, c.line])
        body = {"html": render_markdown(c.text)} if c.markdown else {"text": c.text}
        out.setdefault((c.side, c.line), []).append({"side": c.side, "author": c.author, "time": c.time, **body})
    return out


def apply_hunks(before: str, after: str, accepted: Iterable[int]) -> str:
    """`before` with only the `accepted` hunks applied (the others stay as they were). Accepting all of them gives
    `after` exactly, with nothing accepted `before`; a last line that gets more text after it gets its break."""
    old, new = before.splitlines(), after.splitlines()
    steps = changes(old, new)
    ids = hunk_ids(steps)
    count = len({n for n in ids if n is not None})
    chosen = {_index(n, count, "accepted hunk") for n in accepted}
    if len(chosen) == count:
        return after
    keep_old, keep_new = before.splitlines(True), after.splitlines(True)
    pieces: list[str] = []
    for (tag, i1, i2, j1, j2), n in zip(steps, ids, strict=True):
        pieces += keep_new[j1:j2] if tag != "equal" and n in chosen else keep_old[i1:i2]
    ended = [p if p.splitlines()[0] != p else p + "\n" for p in pieces[:-1]]
    return "".join(ended) + "".join(pieces[-1:])
