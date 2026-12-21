"""The window page."""

from __future__ import annotations

from ardor import Button, Row

from ...components import demo, page
from ...registry import docs
from .state import SysState


def window_basic(s):
    with Row(gap=2, wrap=True, justify="center"):
        yield Button("Maximize", icon="maximize", variant="outline", on_click=SysState.do_window, value="maximize")
        yield Button("Restore", icon="minimize", variant="outline", on_click=SysState.do_window, value="restore")
        yield Button("Bring to front", icon="app-window", variant="outline", on_click=SysState.do_window, value="focus")
        yield Button("Full screen", icon="expand", variant="outline", on_click=SysState.do_window, value="fullscreen")
        yield Button("Always on top", icon="pin", variant="outline", on_click=SysState.do_window, value="on_top")
        yield Button(
            "Release from top", icon="pin-off", variant="outline", on_click=SysState.do_window, value="off_top"
        )
        yield Button("Hide for 2 s", icon="eye-off", variant="outline", on_click=SysState.hide_a_moment)


@docs("effects", "window")
def window_page(s):
    yield page(
        "window",
        "Controls the native window. Does nothing in `--web`.",
        demo(
            window_basic,
            "Default",
            'There is also `"minimize"`; it is left out of the demo so you do not lose the window.',
        ),
        props={
            "action": "`minimize`, `maximize`, `restore`, `focus`, `fullscreen`, `on_top`, `off_top`, `hide` or "
            "`show`. A hidden window gets no clicks: call `show` from a timer or a background task. "
            '`focus_window()` is the same as `window("focus")`.'
        },
    )
