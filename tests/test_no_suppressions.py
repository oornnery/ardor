"""No checker is silenced: a suppression comment hides a problem the code should fix instead.

Scans the Python and JavaScript of `src`, `tests`, `frontend/src`, `tools` and `examples` (not the vendored
`src/ardor/libs` nor `src/ardor/static`, which `tools/build.py` joins from `frontend/`). A suppression that truly
cannot go is listed in `tests/suppressions_allowed.txt`, with a comment saying why.
"""

from __future__ import annotations

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FOLDERS = ("src", "tests", "frontend/src", "tools", "examples")
SKIP = ("src/ardor/libs", "src/ardor/static")
SUFFIXES = {".py", ".js", ".mjs"}
ALLOWED = HERE / "suppressions_allowed.txt"
SUPPRESSION = re.compile(
    r"\b(?:ty|type|pyright): ?ignore\b|\bnoqa\b|\bnosec\b|biome-ignore|eslint-disable|pragma: no cover"
)


def suppressions() -> set[str]:
    """`path: line` (the line stripped) of every suppression comment."""
    found = set()
    for folder in FOLDERS:
        for path in (ROOT / folder).rglob("*"):
            name = path.relative_to(ROOT).as_posix()
            if path.suffix not in SUFFIXES or path == Path(__file__).resolve() or name.startswith(SKIP):
                continue
            for line in path.read_text("utf-8").splitlines():
                if SUPPRESSION.search(line):
                    found.add(f"{name}: {line.strip()}")
    return found


def allowed() -> set[str]:
    lines = ALLOWED.read_text("utf-8").splitlines()
    return {line for line in lines if line and not line.startswith("#")}


def test_pattern_finds_every_kind_of_suppression():
    lines = [
        "x = f()  # ty: ignore[invalid-argument-type]",
        "x = f()  # type: ignore",
        "import os  # noqa: F401",
        "run(cmd)  # nosec B603",
        "// biome-ignore lint/style: reason",
        "/* eslint-disable */",
        "if x:  # pragma: no cover",
    ]
    assert all(SUPPRESSION.search(line) for line in lines)
    assert not SUPPRESSION.search("ignore = type(x)  # a word like ignore or notice is fine")


def test_no_new_suppression():
    assert sorted(suppressions() - allowed()) == [], "fix the code instead (or list it in suppressions_allowed.txt)"


def test_every_allowed_suppression_is_still_there():
    assert sorted(allowed() - suppressions()) == [], "gone from the code: remove it from suppressions_allowed.txt"
