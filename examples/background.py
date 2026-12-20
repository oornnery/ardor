"""Heavy work without freezing the UI: `background` with progress, an `async` handler and a timer with `every`.

uv run python examples/background.py [--web]
"""

import asyncio
import time
from datetime import datetime

from ardor import App, Button, Column, Header, Row, State, Text, ThemeToggle, background, every, stop_every, toast


def crunch(steps: int):
    """Runs in a thread: each yield becomes progress on screen."""
    for i in range(1, steps + 1):
        time.sleep(0.15)
        yield i * 100 // steps
    return "done"


class Jobs(State):
    progress: int = 0
    running: bool = False
    status: str = "idle"
    clock: str = ""
    ticking: bool = False

    def start(self) -> None:
        self.running, self.progress = True, 0
        background(crunch, 20, on_progress=Jobs.on_progress, on_done=Jobs.on_done)

    def on_progress(self, percent: int) -> None:
        self.progress = percent

    def on_done(self, result: str) -> None:
        self.running = False
        toast(f"Job: {result}", tone="success")

    async def fetch(self) -> None:
        self.status = "fetching..."  # shows on screen right away, before the await
        await asyncio.sleep(1.2)
        self.status = f"updated at {datetime.now():%H:%M:%S}"

    def toggle_clock(self) -> None:
        self.ticking = not self.ticking
        if self.ticking:
            every(1, Jobs.tick)
        else:
            stop_every(Jobs.tick)

    def tick(self) -> None:
        self.clock = f"{datetime.now():%H:%M:%S}"


def view(s: Jobs):
    with Header("Background work"):
        yield ThemeToggle()
    with Column(gap=5, pad=6):
        with Row(gap=3):
            yield Button("Run job", icon="play", on_click=Jobs.start, loading=s.running, variant="primary")
            yield Text(f"{s.progress}%", key="progress")
        with Row(gap=3):
            yield Button("Fetch (async)", icon="refresh-cw", on_click=Jobs.fetch, variant="outline")
            yield Text(s.status, muted=True)
        with Row(gap=3):
            yield Button("Stop clock" if s.ticking else "Start clock", icon="clock", on_click=Jobs.toggle_clock)
            yield Text(s.clock or "--:--:--", weight="medium")


if __name__ == "__main__":
    App(Jobs(), view, title="Background").run()
