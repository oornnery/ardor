"""Diff: the difference between two texts."""

from __future__ import annotations

from ardor import Column, Diff, Field, State, TextArea, ToggleGroup

from ..kit import demo, page
from ..registry import docs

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


class DiffState(State):
    mode: str = "unified"
    wrap: bool = False
    text: Field = Field("First line\nSecond line\nThird line\n")


def diff_unified(s):
    yield Diff(BEFORE, AFTER, language="python", filename="orders.py")


def diff_mode(s):
    yield ToggleGroup(DiffState.mode, [("unified", "Unified"), ("split", "Side by side")], required=True)
    yield Diff(BEFORE, AFTER, language="python", filename="orders.py", mode=s.diff.mode, context=1)


def diff_edit(s):
    with Column(gap=3):
        yield TextArea(s.diff.text, label="New text", rows=4)
        yield Diff("First line\nSecond line\nThird line\n", s.diff.text.value, filename="notes.txt")


@docs("content", "Diff")
def diff_page(s):
    yield page(
        "Diff",
        "The difference between two texts, with the line numbers of both versions and the changed parts highlighted.",
        demo(diff_unified, "Unified", "Equal blocks become `N equal lines` and open on click.", width=48),
        demo(diff_mode, "Side by side", "`mode='split'` and `context=1`: fewer equal lines around.", width=48),
        demo(diff_edit, "Live", "Edit the new text: the diff is recomputed on every keystroke.", width=48),
        props={
            "before": "The text before.",
            "after": "The text after; it is what the copy button copies.",
            "language": "Highlight language (those of `Code`); with no value, plain text.",
            "filename": "Name shown in the header.",
            "mode": "`unified` (default) or `split`.",
            "context": "Equal lines kept around each change (3); the rest is collapsed.",
            "wrap": "Wraps long lines instead of scrolling horizontally.",
        },
    )
