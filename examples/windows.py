"""Two frameless windows sharing one state: the main one and an inspector that shows the live state.

    uv run python examples/windows.py
    uv run python examples/windows.py --screenshot /tmp/windows.png --size 900x600

The `TitleBar` drags the window by its title and has minimize, maximize and close buttons. Closing the main
window closes the app; closing the inspector with the X puts the button back to "Open inspector".
With `--web` there is no second window.
"""

import json

from ardor import (
    App,
    Button,
    Code,
    Column,
    Field,
    Input,
    Row,
    State,
    Text,
    ThemeToggle,
    TitleBar,
    close_window,
    open_window,
    window_open,
)

INSPECTOR = "inspector"


class Board(State):
    count: int = 0
    note: Field = Field("Hello, windows")

    def inc(self) -> None:
        self.count += 1

    def dec(self) -> None:
        self.count -= 1

    def reset(self) -> None:
        self.count = 0

    def inspector(self) -> None:
        if window_open(INSPECTOR):
            close_window(INSPECTOR)
        else:
            open_window(INSPECTOR, title="Inspector", size=(420, 520), frameless=True)


def view(s: Board):
    with Column(gap=0, grow=True):
        with TitleBar("Windows"):
            label = "Close inspector" if window_open(INSPECTOR) else "Open inspector"
            yield Button(label, icon="panel-right", variant="ghost", size="sm", on_click=Board.inspector, key="inspect")
            yield ThemeToggle()
        with Column(align="center", justify="center", grow=True, gap=4, pad=6):
            yield Text(str(s.count), size="xl", weight="bold", key="value")
            with Row(gap=2):
                yield Button(icon="minus", on_click=Board.dec, variant="outline", tooltip="Decrease")
                yield Button(icon="plus", on_click=Board.inc, tooltip="Increase")
            yield Input(s.note, label="Note", key="note", width=72)


def inspector(s: Board):
    with Column(gap=0, grow=True):
        yield TitleBar()  # no title: uses the window's ("Inspector")
        with Column(gap=3, pad=4):
            yield Text("The same state as the main window, updated on every change.", muted=True)
            yield Code(
                json.dumps({"count": s.count, "note": s.note.value}, indent=2, ensure_ascii=False),
                lang="json",
                key="state",
            )
            yield Button("Reset from here", on_click=Board.reset, variant="outline", key="reset")


WINDOWS = {INSPECTOR: inspector}

if __name__ == "__main__":
    App(Board(), view, windows=WINDOWS, title="Windows", frameless=True, size=(900, 600)).run()
