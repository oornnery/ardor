"""The save_file page."""

from __future__ import annotations

from ardor import Button, Text

from ...components import demo, page
from ...registry import docs
from .state import SysState


def save_basic(s):
    yield Button("Pick destination", icon="save", variant="outline", on_click=SysState.choose_destination)
    yield Text(s.effects.sys.saved, muted=True, size="sm")


@docs("effects", "save_file")
def save_file_page(s):
    yield page(
        "save_file",
        "Native save dialog. The handler receives the path; writing is up to you. Native mode only.",
        demo(save_basic, "Default", "The demo only shows the path: nothing is written.", width=24),
        props={
            "on_pick": "Handler that receives the path.",
            "name": "Suggested name.",
            "types": "Dialog filters.",
        },
    )
