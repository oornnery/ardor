"""The open_file page."""

from __future__ import annotations

from ardor import Button, Text

from ...components import demo, page
from ...registry import docs
from .state import SysState


def open_basic(s):
    yield Button("Pick images", icon="image", variant="outline", on_click=SysState.choose_files)
    yield Text(s.effects.sys.picked, muted=True, size="sm")


@docs("effects", "open_file")
def open_file_page(s):
    yield page(
        "open_file",
        "Native open-file dialog. The handler receives the tuple of paths. Native mode only.",
        demo(open_basic, "Default", "It opens only on click; cancelling sends an empty tuple.", width=24),
        props={
            "on_pick": "Handler that receives the tuple of paths.",
            "types": "Filters, such as `Images (*.png;*.jpg)`.",
            "multiple": "Allows picking several.",
        },
    )
