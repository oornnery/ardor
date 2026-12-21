"""The Terminal page."""

from __future__ import annotations

from ardor import Button, Row, Terminal, Text

from ...components import demo, page
from ...registry import docs
from .state import EmbedsState
from .terminal_shell import REAL

BOX = "14rem"


def terminal_echo(s):
    yield Terminal(
        "echo",
        on_input=EmbedsState.echo_typed,
        on_resize=EmbedsState.echo_resized,
        height=BOX,
        label="Shell" if REAL else "Echo terminal",
    )


def terminal_stream(s):
    yield Terminal("stream", readonly=True, height=BOX, label="Log stream")
    with Row(gap=3, align="center"):
        yield Button(
            "Stop" if s.embeds.streaming else "Start",
            variant="outline",
            icon="square" if s.embeds.streaming else "play",
            on_click=EmbedsState.stream_toggle,
        )
        yield Button("Clear", variant="ghost", on_click=EmbedsState.wipe, value="stream")
        yield Text(f"{s.embeds.ticks} lines written", muted=True, size="sm")


def terminal_pair(s):
    with Row(gap=3):
        yield Terminal("left", readonly=True, height="10rem", grow=True, label="Left terminal")
        yield Terminal("right", readonly=True, height="10rem", grow=True, label="Right terminal")
    with Row(gap=2):
        yield Button("Write to left", variant="outline", size="sm", on_click=EmbedsState.say, value="left")
        yield Button("Write to right", variant="outline", size="sm", on_click=EmbedsState.say, value="right")
        yield Button("Clear both", variant="ghost", size="sm", on_click=EmbedsState.wipe_both)


@docs("embeds", "Terminal")
def terminal_page(s):
    shown = (
        demo(
            terminal_echo,
            "Shell",
            "Your `$SHELL` on a pseudo-terminal: `on_input` writes the keys to it, a `background` reader sends its "
            "output with `terminal_write` and `on_resize` sets its size. It keeps running when you leave the page and "
            "is killed when the app closes.",
            width=44,
        )
        if REAL
        else demo(
            terminal_echo,
            "Echo",
            "What you type comes back; try `help`, `colors`, `date` and `clear`. It is not a shell: under `--web` and "
            "on Windows the showcase never starts one, because a web page must not get a shell on this machine. The "
            "app gets the keys in `on_input` and answers with `terminal_write`.",
            width=44,
        ),
        demo(
            terminal_stream,
            "Stream",
            "A timer writes coloured lines with `terminal_write`: the screen state does not change, only the "
            "counter does. Leave the page and come back: the output is kept.",
            width=44,
        ),
        demo(
            terminal_pair,
            "Two terminals",
            "Each terminal has its own `key`; `terminal_write(key, ...)` and `terminal_clear(key)` pick one.",
            width=44,
        ),
    )
    yield page(
        "Terminal",
        "A terminal on xterm.js (it ships in the package and loads only when one appears). It shows what the app "
        "writes and reports what the user types; the PTY, ConPTY or SSH on the other side is the app's.",
        *shown,
        also=("terminal_write", "terminal_clear", "terminal_focus"),
        props={
            "key": "Required. Names the terminal for `terminal_write`, `terminal_clear` and `terminal_focus`.",
            "on_input": "Handler `(state, data)`: the text for keys and pastes, to send to the process.",
            "on_resize": "Handler `(state, cols, rows)`: once after it appears and when the size changes.",
            "rows": "Fixed number of rows; the box height decides when empty.",
            "cols": "Fixed number of columns; the box width decides when empty.",
            "font_size": "Text size in px.",
            "scrollback": "Lines kept above the screen.",
            "cursor_blink": "Blinking cursor.",
            "readonly": "Shows output and takes no keys.",
            "height": "Box height: `14rem`, `300`... (`16rem` by default).",
            "label": "Description for screen readers.",
        },
    )
