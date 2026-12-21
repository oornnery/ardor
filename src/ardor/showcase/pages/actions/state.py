"""The actions group state: what its demos change."""

from __future__ import annotations

import asyncio

from ardor import State, confirm, toast


class ActionsState(State):
    clicks: int = 0
    saving: bool = False
    project: bool = True
    bold: bool = False
    italic: bool = True
    pinned: bool = False
    align: str | None = "left"
    formats: tuple[str, ...] = ("bold",)
    layout: str | None = "grid"
    view: str = "month"
    period: str | None = "month"
    fab_clicks: int = 0
    link_clicks: int = 0
    span: str = "week"
    playing: bool = False

    def click(self) -> None:
        self.clicks += 1

    def toggle_play(self) -> None:
        self.playing = not self.playing

    async def save(self) -> None:
        self.saving = True
        await asyncio.sleep(1.5)
        self.saving = False
        toast("Changes saved", tone="success")

    def ask_delete(self) -> None:
        confirm(
            "The project and its files are gone for good.",
            ActionsState.delete,
            title="Delete the project?",
            yes="Delete",
            destructive=True,
        )

    def delete(self) -> None:
        self.project = False
        toast("Project deleted", tone="destructive")

    def restore(self) -> None:
        self.project = True

    def new_fab(self) -> None:
        self.fab_clicks += 1

    def to_top(self) -> None:
        toast("Back to the top")

    def pick_span(self, span: str) -> None:
        self.span = span

    def link_pick(self, name: str) -> None:
        self.link_clicks += 1
        toast(f"You opened {name}")
