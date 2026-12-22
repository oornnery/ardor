"""The export_page page."""

from __future__ import annotations

from ardor import Button, Text

from ...components import demo, page
from ...registry import docs
from .state import SysState


def export_basic(s):
    yield Button("Save a picture", icon="image", variant="outline", on_click=SysState.take_picture)
    yield Text(s.effects.sys.picture, muted=True, size="sm")


@docs("effects", "export_page")
def export_page_page(s):
    yield page(
        "export_page",
        "Saves a PNG of the window the event came from. Native mode only: `--web` raises `NotImplementedError`. "
        "Pair it with `save_file` to let the user choose where.",
        demo(export_basic, "Default", "Pick a `.png` path: the picture is taken after the dialog closes.", width=24),
        props={
            "path": "Where to write the PNG (must end in `.png`).",
            "on_done": "Handler `(state, path)` that runs once the file is written.",
        },
    )
