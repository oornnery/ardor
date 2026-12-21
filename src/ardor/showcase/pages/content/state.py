"""The content group state: what its demos change."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta

from ardor import DiffComment, DiffHunk, DiffLine, Field, State, toast

SAMPLE_MARKDOWN = """## Release notes

This release brings new **themes** and *shortcuts*. See the full `CHANGELOG`.

- Cards with a corner action
- Table with filter and pagination

> Update with `uv add ardor`.
"""


class ContentState(State):
    progress: int = 30
    running: bool = False
    step: int = 1
    step_v: int = 1
    step_error: bool = False
    banner_open: bool = True
    alert_open: bool = True
    loaded: bool = False
    loading: bool = False
    md: Field = Field(SAMPLE_MARKDOWN)
    item_pick: str = ""
    saved_at: datetime = datetime.now() - timedelta(minutes=3)
    plan: str = "Pro"
    notified: bool = False
    plan_pro: bool = True
    has_project: bool = False
    project: Field = Field()
    period: str = "month"
    icon_size: int = 24
    group_max: int = 4
    qr_text: Field = Field("https://example.com")
    qr_ssid: Field = Field("Home network")
    qr_password: Field = Field("correct horse")
    qr_palette: str = "navy"

    def notify(self) -> None:
        self.notified = True
        toast("Invite sent", description="ann@example.com", tone="success")

    def add_project(self) -> None:
        self.has_project = True

    def remove_project(self) -> None:
        self.has_project = False

    def clear_project(self) -> None:
        self.project = Field()

    def create_project(self) -> None:
        toast("Project created", tone="success", description=self.project.value or "no name")
        self.project = Field()

    def undo_notify(self) -> None:
        self.notified = False

    def toggle_plan(self) -> None:
        self.plan_pro = not self.plan_pro

    async def run_progress(self) -> None:
        self.running, self.progress = True, 0
        while self.progress < 100:
            await asyncio.sleep(0.15)
            self.progress = min(100, self.progress + 10)
        self.running = False
        toast("Upload complete", tone="success")

    def bump(self, delta: int) -> None:
        self.progress = max(0, min(100, self.progress + delta))

    def less(self) -> None:
        self.bump(-10)

    def more(self) -> None:
        self.bump(10)

    def toggle_step_error(self) -> None:
        self.step_error = not self.step_error

    def next_step(self) -> None:
        self.step = (self.step + 1) % 5  # 4 is past the last of the 4 steps: every one done; then it starts over

    def prev_step(self) -> None:
        self.step = max(self.step - 1, 0)

    def close_banner(self) -> None:
        self.banner_open = False

    def reopen_banner(self) -> None:
        self.banner_open = True

    def close_alert(self) -> None:
        self.alert_open = False

    def reopen_alert(self) -> None:
        self.alert_open = True

    async def load(self) -> None:
        self.loading, self.loaded = True, False
        await asyncio.sleep(1.5)
        self.loading, self.loaded = False, True

    def reset_load(self) -> None:
        self.loaded = False

    def pick_item(self, name: str) -> None:
        self.item_pick = name

    def save(self) -> None:
        self.saved_at = datetime.now()
        toast("Saved just now")


class DiffState(State):
    mode: str = "unified"
    wrap: bool = False
    text: Field = Field("First line\nSecond line\nThird line\n")
    resolved: tuple[tuple[int, str], ...] = ()
    comments: tuple[DiffComment, ...] = (
        DiffComment("new", 4, "Why `Path` and not a plain string?", author="Ana", time="2 min ago", markdown=True),
    )
    target: DiffLine | None = None
    remark: Field = Field()

    def decide(self, hunk: DiffHunk, how: str) -> None:
        self.resolved = (*(r for r in self.resolved if r[0] != hunk.index), (hunk.index, how))

    def accept(self, hunk: DiffHunk) -> None:
        self.decide(hunk, "accepted")

    def reject(self, hunk: DiffHunk) -> None:
        self.decide(hunk, "rejected")

    def undo(self) -> None:
        self.resolved = ()

    def comment_on(self, line: DiffLine) -> None:
        self.target = line

    def send_remark(self) -> None:
        text = self.remark.value.strip()
        if self.target is not None and text:
            self.comments = (*self.comments, DiffComment(self.target.side, self.target.line, text, author="You"))
        self.cancel_remark()

    def cancel_remark(self) -> None:
        self.target, self.remark = None, Field()
