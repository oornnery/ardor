"""Own title bar for the frameless window (`App(frameless=True)` or `open_window(..., frameless=True)`)."""

from __future__ import annotations

from typing import Any

from ..effects.effects import _frame, close_window, window
from ..icons import icon_svg
from ..tree import Node

_BUTTONS = ("minimize", "maximize", "close")


def _button(action: Any) -> str:
    """Validate the button the page sent."""
    if action not in _BUTTONS:
        raise ValueError(f"window button expected: {', '.join(_BUTTONS)}")
    return action


def _press(state: Any, action: str) -> None:
    """Internal button handler: acts on the window the click came from (closing the main one closes the app)."""
    if action == "close":
        close_window()
    else:
        window("minimize" if action == "minimize" else "toggle_maximize")


class TitleBar(Node):
    """The bar at the top of a frameless window: title, drag area, children on the right, and the
    minimize, maximize/restore and close buttons. Double-clicking the title maximizes or restores.

    ```python
    App(Notes(), view, frameless=True)

    def view(s):
        with Column(gap=0):
            with TitleBar():          # no title: uses the window title
                yield ThemeToggle()
            ...
    ```

    In a framed window (and under `--web`) the buttons do not appear: only the title bar stays.
    """

    kind = "titlebar"

    def __init__(self, title: str | None = None, *children: Any, **props: Any) -> None:
        frame = _frame.get()
        controls = frame is not None and frame.frameless
        icons = {"minimize": "minus", "maximize": "square", "restore": "copy", "close": "x"} if controls else {}
        super().__init__(
            *children,
            title=title if title is not None else frame.title if frame else "",
            controls=controls or None,
            **{f"icon_{name}": icon_svg(icon) for name, icon in icons.items()},
            **props,
        )
        if controls:
            self.on("window", _press, clean=_button)
