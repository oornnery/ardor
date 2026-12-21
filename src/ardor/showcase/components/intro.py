"""`intro`: the title and the lead paragraph at the top of every page."""

from __future__ import annotations

from ardor import Column, Heading

from .prose import prose


def intro(title: str, description: str):
    with Column(gap=2, key="intro"):
        yield Heading(title, level=1)
        yield prose(description, size="base")
