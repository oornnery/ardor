"""The Diff page."""

from __future__ import annotations

from ardor import Button, Code, Column, Diff, Row, Text, TextArea, ToggleGroup, apply_hunks

from ...components import demo, page
from ...registry import docs
from .state import DiffState

BEFORE = """import json


def load(path):
    with open(path) as f:
        data = json.load(f)
    print("read", path)
    return data


def total(items):
    result = 0
    for item in items:
        result += item["price"]
    return result


def main():
    items = load("orders.json")
    print(total(items))


if __name__ == "__main__":
    main()
"""


AFTER = """import json
from pathlib import Path


def load(path: Path) -> list[dict]:
    return json.loads(path.read_text())


def total(items):
    result = 0
    for item in items:
        result += item["price"] * item.get("qty", 1)
    return result


def main():
    items = load(Path("orders.json"))
    print(total(items))


if __name__ == "__main__":
    main()
"""


def diff_unified(s):
    yield Diff(BEFORE, AFTER, language="python", filename="orders.py")


def diff_mode(s):
    yield ToggleGroup(DiffState.mode, [("unified", "Unified"), ("split", "Side by side")], required=True)
    yield Diff(BEFORE, AFTER, language="python", filename="orders.py", mode=s.diff.mode, context=1)


def diff_edit(s):
    with Column(gap=3):
        yield TextArea(s.diff.text, label="New text", rows=4)
        yield Diff("First line\nSecond line\nThird line\n", s.diff.text.value, filename="notes.txt")


def diff_review(s):
    accepted = {i for i, how in s.diff.resolved if how == "accepted"}
    with Column(gap=3):
        yield Diff(
            BEFORE,
            AFTER,
            language="python",
            filename="orders.py",
            on_accept=DiffState.accept,
            on_reject=DiffState.reject,
            resolved=s.diff.resolved,
        )
        with Row(gap=2):
            yield Button("Start over", variant="outline", size="sm", on_click=DiffState.undo)
            yield Text(f"{len(accepted)} accepted: apply_hunks builds the text below.", muted=True)
        yield Code(apply_hunks(BEFORE, AFTER, accepted), language="python")


def diff_comments(s):
    with Column(gap=3):
        yield Diff(
            BEFORE,
            AFTER,
            language="python",
            filename="orders.py",
            mode="split",
            context=1,
            on_comment=DiffState.comment_on,
            comments=s.diff.comments,
        )
        if s.diff.target is not None:
            yield TextArea(s.diff.remark, label=f"Comment on {s.diff.target.side} line {s.diff.target.line}", rows=2)
            with Row(gap=2):
                yield Button("Comment", size="sm", on_click=DiffState.send_remark)
                yield Button("Cancel", variant="outline", size="sm", on_click=DiffState.cancel_remark)


@docs("content", "Diff")
def diff_page(s):
    yield page(
        "Diff",
        "The difference between two texts, with the line numbers of both versions and the changed parts highlighted.",
        demo(diff_unified, "Unified", "Equal blocks become `N equal lines` and open on click.", width=48),
        demo(diff_mode, "Side by side", "`mode='split'` and `context=1`: fewer equal lines around.", width=48),
        demo(diff_edit, "Live", "Edit the new text: the diff is recomputed on every keystroke.", width=48),
        demo(
            diff_review,
            "Accept and reject hunks",
            "Each hunk has Accept and Reject; a decided hunk collapses. `apply_hunks` builds the text.",
            width=48,
        ),
        demo(
            diff_comments,
            "Comments on lines",
            "A `+` shows on hover or focus; `on_comment` gets the side and the line, `comments` draws the threads.",
            width=48,
        ),
        props={
            "before": "The text before.",
            "after": "The text after; it is what the copy button copies.",
            "language": "Highlight language (those of `Code`); with no value, plain text.",
            "filename": "Name shown in the header.",
            "mode": "`unified` (default) or `split`.",
            "context": "Equal lines kept around each change (3); the rest is collapsed.",
            "wrap": "Wraps long lines instead of scrolling horizontally.",
            "on_accept": "`handler(state, DiffHunk(index, old_start, old_lines, new_start, new_lines))`; adds Accept.",
            "on_reject": "The same for Reject.",
            "resolved": '`{hunk: "accepted" or "rejected"}` (or pairs): those hunks collapse, with a badge.',
            "on_comment": "`handler(state, DiffLine(side, line))` from the `+` of a line: `old` or `new`, a file line.",
            "comments": "`DiffComment(side, line, text, author=, time=, markdown=)` drawn under their lines.",
        },
    )
