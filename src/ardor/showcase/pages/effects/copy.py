"""The copy page."""

from __future__ import annotations

from ardor import Button, Input

from ...components import demo, page
from ...registry import docs
from .state import SysState


def copy_basic(s):
    yield Input(s.effects.sys.link, label="Link to share")
    yield Button("Copy link", icon="copy", variant="outline", on_click=SysState.copy_link)


@docs("effects", "copy")
def copy_page(s):
    yield page(
        "copy",
        "Copies a text to the clipboard.",
        demo(copy_basic, "Default", "Paste somewhere else to check.", width=22),
        props={"text": "The text to copy."},
    )
