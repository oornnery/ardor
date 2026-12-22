"""Native scenario for `export_page`: a click writes a real PNG of the window, the size of the page and not blank."""

from __future__ import annotations

import tempfile
import time
from pathlib import Path
from typing import Any

from ardor import App, Badge, Button, Card, Column, State, Text, export_page

OUT = Path(tempfile.gettempdir()) / "ardor-native-export" / "page.png"


class Shot(State):
    done: str = ""

    def take(self) -> None:
        export_page(OUT, on_done=Shot.finished)

    def finished(self, path: str) -> None:
        self.done = path


def shot_view(s: Shot):
    with Column(gap=3, pad=4):
        with Card():
            yield Text("Export", size="lg")
            yield Badge("pictured")
        yield Button("take", on_click=Shot.take, key="take")
        yield Text(s.done, key="done")


def export_app() -> App[Any]:
    OUT.parent.mkdir(exist_ok=True)
    OUT.unlink(missing_ok=True)
    return App(Shot(), shot_view)


def export(page: Any) -> dict[str, Any]:
    from qtpy.QtGui import QImage

    time.sleep(1.0)  # fonts and entrance animations, as `--screenshot` waits
    page.click("[data-key=take]")
    page.until("document.querySelector('[data-key=done]').textContent.length > 0")
    image = QImage(str(OUT))
    width, height = page.js("[innerWidth, innerHeight]")
    assert (image.width(), image.height()) == (width, height), (image.width(), image.height(), width, height)
    colors = {image.pixel(x, y) for x in range(0, image.width(), 8) for y in range(0, image.height(), 8)}
    assert len(colors) > 3, f"the picture looks blank: {len(colors)} colors"
    return {"size": [image.width(), image.height()], "colors": len(colors)}
