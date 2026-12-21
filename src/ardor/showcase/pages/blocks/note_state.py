"""State of the note demos: properties, emoji, note header, tags and search."""

from __future__ import annotations

from typing import Any

from ardor import Block, Field, State

from ...data.media import PHOTO
from .note_samples import NOTE_BLOCKS, NOTE_VALUES, VALUES

RECENT = 8  # emoji kept in the "Recent" tab


class NoteState(State):
    values: tuple[tuple[str, Any], ...] = VALUES
    emoji: str = ""
    chosen: Field = Field()
    recent: tuple[str, ...] = ()
    title: str = "Trip plan"
    icon: str = "🌍"
    cover: str = PHOTO
    cover_action: str = ""
    note_values: tuple[tuple[str, Any], ...] = NOTE_VALUES
    note_blocks: tuple[Block, ...] = NOTE_BLOCKS
    tags: tuple[str, ...] = ()
    query: str = "hat"
    opened: str = ""
    added: int = 0

    def set_prop(self, name: str, value: Any) -> None:
        self.values = tuple((k, value if k == name else v) for k, v in self.values)

    def add_prop(self) -> None:
        self.added += 1

    def pick_emoji(self, emoji: str) -> None:
        self.emoji = emoji
        self.recent = (emoji, *(e for e in self.recent if e != emoji))[:RECENT]

    def rename(self, title: str) -> None:
        self.title = title

    def set_icon(self, emoji: str) -> None:
        self.icon = emoji

    def set_cover(self, action: str) -> None:
        self.cover_action = action
        self.cover = "" if action == "remove" else PHOTO

    def set_note_prop(self, name: str, value: Any) -> None:
        self.note_values = tuple((k, value if k == name else v) for k, v in self.note_values)

    def edit_note(self, blocks: tuple[Block, ...]) -> None:
        self.note_blocks = blocks

    def pick_tags(self, tags: tuple[str, ...]) -> None:
        self.tags = tags

    def search(self, text: str) -> None:
        self.query = text

    def open_result(self, page_id: str) -> None:
        self.opened = page_id
