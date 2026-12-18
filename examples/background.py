"""Trabalho pesado sem travar a tela: `background` com progresso, handler `async` e timer com `every`.

uv run python examples/background.py [--web]
"""

import asyncio
import time
from datetime import datetime

from ardor import App, Button, Column, Header, Row, State, Text, ThemeToggle, background, every, stop_every, toast


def crunch(steps: int):
    """Roda numa thread: cada yield vira progresso na tela."""
    for i in range(1, steps + 1):
        time.sleep(0.15)
        yield i * 100 // steps
    return "pronto"


class Jobs(State):
    progress: int = 0
    running: bool = False
    status: str = "parado"
    clock: str = ""
    ticking: bool = False

    def start(self) -> None:
        self.running, self.progress = True, 0
        background(crunch, 20, on_progress=Jobs.on_progress, on_done=Jobs.on_done)

    def on_progress(self, percent: int) -> None:
        self.progress = percent

    def on_done(self, result: str) -> None:
        self.running = False
        toast(f"Tarefa: {result}", tone="success")

    async def fetch(self) -> None:
        self.status = "buscando..."  # aparece na tela já, antes do await
        await asyncio.sleep(1.2)
        self.status = f"atualizado às {datetime.now():%H:%M:%S}"

    def toggle_clock(self) -> None:
        self.ticking = not self.ticking
        if self.ticking:
            every(1, Jobs.tick)
        else:
            stop_every(Jobs.tick)

    def tick(self) -> None:
        self.clock = f"{datetime.now():%H:%M:%S}"


def view(s: Jobs):
    with Header("Trabalho em segundo plano"):
        yield ThemeToggle()
    with Column(gap=5, pad=6):
        with Row(gap=3):
            yield Button("Rodar tarefa", icon="play", on_click=Jobs.start, loading=s.running, variant="primary")
            yield Text(f"{s.progress}%", key="progress")
        with Row(gap=3):
            yield Button("Buscar (async)", icon="refresh-cw", on_click=Jobs.fetch, variant="outline")
            yield Text(s.status, muted=True)
        with Row(gap=3):
            yield Button("Parar relógio" if s.ticking else "Ligar relógio", icon="clock", on_click=Jobs.toggle_clock)
            yield Text(s.clock or "--:--:--", weight="medium")


if __name__ == "__main__":
    App(Jobs(), view, title="Segundo plano").run()
