"""The status bar: how many components have a page."""

from __future__ import annotations

from ardor import Badge, Spacer, StatusBar, Text

from ..registry import DOCS, GROUPS
from ..state import Showcase

TOTAL = sum(len(g.names) for g in GROUPS.values())


def status(s: Showcase):
    with StatusBar():
        yield Text(f"{len(DOCS)} of {TOTAL} components documented", size="xs", muted=True)
        yield Spacer()
        yield Badge("Ctrl+K search", tone="outline")
