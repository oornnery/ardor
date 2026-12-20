"""The open_path page."""

from __future__ import annotations

from ardor import Button, Row

from ...components import demo, page
from ...registry import docs
from .state import SysState


def open_path_basic(s):
    with Row(gap=2, wrap=True, justify="center"):
        yield Button("Open the home folder", icon="folder-open", variant="outline", on_click=SysState.open_here)
        yield Button("Show this file", icon="folder-search", variant="outline", on_click=SysState.reveal_here)


@docs("effects", "open_path")
def open_path_page(s):
    yield page(
        "open_path",
        "Opens a file or a folder in the system default app; `reveal_path` shows the file in the file "
        "manager. The path must exist and a URL does not count. Nothing is opened in `--web`.",
        demo(open_path_basic, "Default", "Really opens in native mode; the `Tester` only records the request."),
        also=("reveal_path",),
        props={"path": "The path of an existing file or folder."},
    )
