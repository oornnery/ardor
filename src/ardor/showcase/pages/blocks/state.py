"""The blocks group state: what its demos change."""

from __future__ import annotations

from ardor import Block, State, blocks_to_markdown

from .samples import DOC


class BlocksState(State):
    doc: tuple[Block, ...] = DOC
    markdown: str = ""
    changes: int = 0

    def edited(self, blocks: tuple[Block, ...]) -> None:
        self.doc = blocks
        self.changes += 1

    def export(self) -> None:
        self.markdown = blocks_to_markdown(self.doc)
