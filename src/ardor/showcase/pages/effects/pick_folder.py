"""The pick_folder page."""

from __future__ import annotations

from ardor import Button, Text

from ...components import demo, page
from ...registry import docs
from .state import SysState


def folder_basic(s):
    yield Button("Pick folder", icon="folder-open", variant="outline", on_click=SysState.choose_folder)
    yield Text(s.effects.sys.folder, muted=True, size="sm", truncate=True)


@docs("effects", "pick_folder")
def pick_folder_page(s):
    yield page(
        "pick_folder",
        "Native pick-folder dialog. The handler receives the path. Native mode only.",
        demo(folder_basic, "Default", width=24),
        props={"on_pick": "Handler that receives the path."},
    )
