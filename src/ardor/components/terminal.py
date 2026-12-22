"""`Terminal`: an xterm.js terminal that shows what the app writes and reports what the user types.

xterm.js ships inside the package (`libs/xterm/`) and loads only when a terminal is on screen.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any

from ..effects.page import TERMINAL_KEY_MAX, _terminal_replay
from ..l10n import pick
from ..tree import Node

INPUT_MAX = 16_384  # characters of one `on_input` event; the page splits a bigger paste
COLS_RANGE = (2, 1000)
ROWS_RANGE = (1, 1000)
FONT_RANGE = (6, 72)
SCROLLBACK_MAX = 100_000  # lines


def _int_in(value: Any, what: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f"Terminal: {what} must be an integer from {low} to {high}, got {value!r}")
    return value


def _typed(data: Any) -> str:
    """What the page sends for `on_input`: a text xterm made from keys or a paste, small and valid UTF-8."""
    if not isinstance(data, str) or len(data) > INPUT_MAX:
        raise ValueError(f"Terminal: input must be a text of up to {INPUT_MAX} characters")
    try:
        data.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("Terminal: input is not valid text") from None
    return data


def _size(data: Any) -> tuple[int, int]:
    if not isinstance(data, (list, tuple)) or len(data) != 2:
        raise ValueError(f"Terminal: size must be [cols, rows], got {data!r}")
    return _int_in(data[0], "cols", *COLS_RANGE), _int_in(data[1], "rows", *ROWS_RANGE)


def _spread(fn: Callable[..., Any]) -> Callable[..., Any]:
    """`on_resize(state, cols, rows)`: the event carries one value, the handler takes two."""

    @wraps(fn)
    def call(state: Any, size: tuple[int, int]) -> Any:
        return fn(state, *size)

    return call


def _mounted(key: str) -> Callable[[Any], None]:
    def ready(state: Any) -> None:
        _terminal_replay(key)

    return ready


class Terminal(Node):
    """Terminal on xterm.js. You write to it with `terminal_write(key, data)`; the user's keys arrive in `on_input`.

    `Terminal("sh", on_input=Shell.typed, on_resize=Shell.resized, height="24rem")`

    - `key`: required. It names the terminal: `terminal_write`, `terminal_clear` and `terminal_focus` use it, and
      the output kept for it (1 MB, in the session, not in the `State`) comes back if the terminal is rebuilt.
    - `on_input(state, data)`: the text xterm emits for keys and pastes (`"\\r"` for Enter, `"\\x03"` for Ctrl+C...),
      up to `INPUT_MAX` characters per event. Send it to the process as UTF-8.
    - `on_resize(state, cols, rows)`: once after it appears and whenever the size changes (a PTY needs it).
    - `rows`, `cols`: fix that size; without them the terminal fills its box.
    - `readonly`: shows output and takes no keys.

    Output is untrusted: it only goes to xterm's parser, never into the page as HTML, and links in it are not opened.
    While the terminal has the focus, app shortcuts (`App(keys=...)`) and `ctrl+k` do not fire, because the shell
    needs those keys. `ctrl+shift+<letter>` (except C and V) still reaches the app: `ctrl+shift+p` works as always.
    `ctrl+shift+c` copies the selection and `ctrl+shift+v` pastes. Tab goes to the shell; `ctrl+f6` leaves the
    terminal for the next control (`ctrl+shift+f6` for the previous one).
    """

    kind = "terminal"

    def __init__(
        self,
        key: str,
        *,
        on_input: Callable[..., Any] | None = None,
        on_resize: Callable[..., Any] | None = None,
        rows: int | None = None,
        cols: int | None = None,
        font_size: int = 13,
        scrollback: int = 5000,
        cursor_blink: bool = True,
        readonly: bool = False,
        height: str | int | None = None,
        label: str | None = None,
        **props: Any,
    ) -> None:
        if not isinstance(key, str) or not 0 < len(key) <= TERMINAL_KEY_MAX:
            raise ValueError(f"Terminal: key must be a text of 1 to {TERMINAL_KEY_MAX} characters, got {key!r}")
        super().__init__(
            key=key,
            rows=None if rows is None else _int_in(rows, "rows", *ROWS_RANGE),
            cols=None if cols is None else _int_in(cols, "cols", *COLS_RANGE),
            font_size=_int_in(font_size, "font_size", *FONT_RANGE),
            scrollback=_int_in(scrollback, "scrollback", 0, SCROLLBACK_MAX),
            cursor_blink=bool(cursor_blink),
            readonly=bool(readonly),
            height=height,
            label=str(pick(label, "terminal.label")),
            **props,
        )
        self.on("ready", _mounted(key))
        self.on("input", on_input, clean=_typed)
        if on_resize is not None:
            self.on("resize", _spread(on_resize), clean=_size)
