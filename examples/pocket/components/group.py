"""A bordered list of rows with a line between them, under a small title."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from ardor import Column, ItemGroup, Row, Separator, Text

PANEL = {
    "border": "1px solid var(--border)",
    "border-radius": "calc(var(--radius) + 4px)",
    "background": "var(--card)",
    "overflow": "hidden",
}


def group(title: str, rows: Iterable[Any], *, end: Any = None, key: str):
    with Column(gap=2, key=key):
        with Row(justify="between", css={"padding": "0 0.25rem"}):
            yield Text(title, size="sm", weight="medium", muted=True)
            if end is not None:
                yield end
        with ItemGroup(css=PANEL):
            for index, row in enumerate(rows):
                if index:
                    yield Separator(key=f"{key}-line-{index}")
                yield row
