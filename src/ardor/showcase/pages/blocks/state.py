"""The blocks group state: what its demos change."""

from __future__ import annotations

from ardor import Block, State, blocks_to_markdown

from .samples import DOC, NOTES, PAGES


class BlocksState(State):
    doc: tuple[Block, ...] = DOC
    markdown: str = ""
    changes: int = 0
    notes: tuple[Block, ...] = NOTES
    shown_pages: tuple[tuple[str, ...], ...] = PAGES
    opened: str = ""

    def edited(self, blocks: tuple[Block, ...]) -> None:
        self.doc = blocks
        self.changes += 1

    def noted(self, blocks: tuple[Block, ...]) -> None:
        self.notes = blocks

    def export(self) -> None:
        self.markdown = blocks_to_markdown(self.doc)

    def find_page(self, text: str) -> None:
        text = text.lower()
        self.shown_pages = tuple(p for p in PAGES if text in p[0] or text in p[1].lower())

    def open_page(self, page_id: str) -> None:
        self.opened = page_id
