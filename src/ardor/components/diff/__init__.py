"""Re-exports the public names of `diff.py`."""

from .diff import (
    MAX_INTRALINE_CHARS,
    Diff,
    DiffComment,
    DiffHunk,
    DiffLine,
    DiffMode,
    diff_rows,
)

__all__ = [
    "MAX_INTRALINE_CHARS",
    "Diff",
    "DiffComment",
    "DiffHunk",
    "DiffLine",
    "DiffMode",
    "diff_rows",
]
