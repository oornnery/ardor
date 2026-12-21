"""State of the MarkdownEditor demos."""

from __future__ import annotations

from ardor import State

from .md_samples import GUIDE_TEXT, SHORT_TEXT


class MarkdownState(State):
    live: str = GUIDE_TEXT
    source: str = SHORT_TEXT
    notes: str = GUIDE_TEXT
    notes_mode: str = "split"
    last_mode: str = ""

    def picked(self, mode: str) -> None:
        self.last_mode = mode
