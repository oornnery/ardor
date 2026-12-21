"""The blocks group state: what its demos change."""

from __future__ import annotations

from ardor import Block, State, blocks_to_markdown

from .samples import DOC, GUIDE, NOTES, PAGES, WIKI


class BlocksState(State):
    doc: tuple[Block, ...] = DOC
    markdown: str = ""
    changes: int = 0
    notes: tuple[Block, ...] = NOTES
    shown_pages: tuple[tuple[str, ...], ...] = PAGES
    opened: str = ""
    guide: tuple[Block, ...] = GUIDE
    outline_pick: str = ""
    wiki: tuple[tuple[str, tuple[Block, ...]], ...] = WIKI
    wiki_page: str = "home"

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

    def pick_heading(self, heading_id: str) -> None:
        self.outline_pick = heading_id

    def wiki_edit(self, blocks: tuple[Block, ...]) -> None:
        self.wiki = tuple((pid, blocks if pid == self.wiki_page else doc) for pid, doc in self.wiki)

    def wiki_open(self, page_id: str) -> None:
        self.wiki_page = page_id
