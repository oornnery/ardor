"""The blocks group state: what its demos change."""

from __future__ import annotations

import re
from dataclasses import replace

from ardor import Block, BlockChange, State, blocks_to_markdown

from .samples import DOC, FILES, GUIDE, NOTES, PAGES, REPORT, REVIEW, SHARED, SYNCED, WIKI, ZOOM


class BlocksState(State):
    doc: tuple[Block, ...] = DOC
    markdown: str = ""
    changes: int = 0
    notes: tuple[Block, ...] = NOTES
    all_pages: tuple[tuple[str | None, ...], ...] = PAGES
    shown_pages: tuple[tuple[str | None, ...], ...] = PAGES
    opened: str = ""
    guide: tuple[Block, ...] = GUIDE
    outline_pick: str = ""
    wiki: tuple[tuple[str, tuple[Block, ...]], ...] = WIKI
    wiki_page: str = "home"
    files: tuple[Block, ...] = FILES
    file_opened: str = ""
    stored: tuple[Block, ...] = DOC[:6]
    log: tuple[str, ...] = ()
    zoom: tuple[Block, ...] = ZOOM
    root: str | None = None
    report: tuple[Block, ...] = REPORT
    charts_made: int = 2
    review: tuple[Block, ...] = REVIEW
    quotes_made: int = 0
    synced: tuple[Block, ...] = SYNCED
    shared: tuple[Block, ...] = SHARED
    source_log: str = ""

    def edited(self, blocks: tuple[Block, ...]) -> None:
        self.doc = blocks
        self.changes += 1

    def noted(self, blocks: tuple[Block, ...]) -> None:
        self.notes = blocks

    def export(self) -> None:
        self.markdown = blocks_to_markdown(self.doc)

    def find_page(self, text: str) -> None:
        text = text.lower()
        self.shown_pages = tuple(p for p in self.all_pages if text in str(p[0]) or text in str(p[1]).lower())

    def create_page(self, title: str) -> tuple[str, str]:
        """The "Create" row of `[[`: makes the page and tells the editor its id and title."""
        title = title.strip()
        page_id = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "page"
        self.all_pages = (*self.all_pages, (page_id, title, None, "Inbox"))
        self.shown_pages = self.all_pages
        return page_id, title

    def open_page(self, page_id: str) -> None:
        self.opened = page_id

    def pick_heading(self, heading_id: str) -> None:
        self.outline_pick = heading_id

    def wiki_edit(self, blocks: tuple[Block, ...]) -> None:
        self.wiki = tuple((pid, blocks if pid == self.wiki_page else doc) for pid, doc in self.wiki)

    def wiki_open(self, page_id: str) -> None:
        self.wiki_page = page_id

    def filed(self, blocks: tuple[Block, ...]) -> None:
        self.files = blocks

    def file_open(self, block_id: str) -> None:
        self.file_opened = next(b.name for b in self.files if b.id == block_id)

    def stored_edit(self, blocks: tuple[Block, ...]) -> None:
        self.stored = blocks

    def persist(self, changes: list[BlockChange]) -> None:
        self.log = (*(f"{c.kind} {c.id}" for c in changes), *self.log)[:8]

    def zoomed(self, blocks: tuple[Block, ...]) -> None:
        self.zoom = blocks

    def focus(self, block_id: str | None) -> None:
        self.root = block_id

    def reported(self, blocks: tuple[Block, ...]) -> None:
        self.report = blocks

    def insert_chart(self, block_id: str, key: str) -> None:
        """The app's entry of the `/` list: a new `view` block under the one the person typed in."""
        self.charts_made += 1
        at = next(n for n, b in enumerate(self.report) if b.id == block_id)
        here = self.report[at]
        chart = Block(f"chart{self.charts_made}", "view", parent=here.parent, col=here.col)
        self.report = (*self.report[: at + 1], chart, *self.report[at + 1 :])

    def move_to_top(self, block_id: str, key: str) -> None:
        """The app's entry of the block menu; the stable sort keeps the others in order."""
        moved = tuple(replace(b, parent="", col=0) if b.id == block_id else b for b in self.report)
        self.report = tuple(sorted(moved, key=lambda b: b.id != block_id))

    def reviewed(self, blocks: tuple[Block, ...]) -> None:
        self.review = blocks

    def merge(self, block_ids: tuple[str, ...], key: str) -> None:
        """The app's entry for several blocks: the lines of text among them become one, in the place of the first."""
        lines = [b for b in self.review if b.id in block_ids and b.type in ("paragraph", "bullet", "number", "todo")]
        if len(lines) < 2:
            return
        gone = {b.id for b in lines[1:]}
        whole = replace(lines[0], text=" ".join(b.text for b in lines))
        self.review = tuple(whole if b.id == whole.id else b for b in self.review if b.id not in gone)

    def quote(self, block_id: str, start: int, end: int, key: str) -> None:
        """The app's button over selected text: the piece also goes to a quote under its block."""
        self.quotes_made += 1
        at = next(n for n, b in enumerate(self.review) if b.id == block_id)
        here = self.review[at]
        piece = here.text[start:end].replace("\n", " ")
        quote = Block(f"quote{self.quotes_made}", "quote", piece, parent=here.parent, col=here.col)
        self.review = (*self.review[: at + 1], quote, *self.review[at + 1 :])

    def synced_edit(self, blocks: tuple[Block, ...]) -> None:
        self.synced = blocks

    def shared_edit(self, blocks: tuple[Block, ...]) -> None:
        self.shared = blocks

    def source_edit(self, source_id: str, changes: list[BlockChange]) -> None:
        updated = {c.id: c.block for c in changes if c.block}
        self.shared = tuple(updated.get(b.id, b) for b in self.shared)
        self.source_log = f"{source_id}: {', '.join(f'{c.kind} {c.id}' for c in changes)}"
