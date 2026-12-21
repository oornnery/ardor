"""The embeds group state: what its demos change."""

from __future__ import annotations

from ardor import (
    CodeCompletion,
    CodeCursor,
    CodeLocation,
    CodePosition,
    Field,
    Marker,
    State,
    code_goto,
    every,
    stop_every,
    terminal_clear,
    terminal_write,
    toast,
)

from . import code_editor_demo as demo_code
from .terminal_shell import BANNER, PROMPT, answer

SAMPLE = "graph TD\n    Python --> ardor\n    ardor --> Window"
LEVELS = (("INFO", "36"), ("INFO", "36"), ("INFO", "32"), ("WARN", "33"), ("INFO", "36"), ("ERROR", "31"))
STREAM_EVERY_S = 0.25
STOPS = (Marker(40.7580, -73.9855, "Times Square"), Marker(40.7829, -73.9654, "Central Park"))


class EmbedsState(State):
    diagram: str = "flow"
    code: Field = Field(SAMPLE)
    zoom: int = 13
    stops: tuple[Marker, ...] = STOPS
    last: str = "Click the map to mark a point."

    def add_stop(self, point: tuple[float, float]) -> None:
        lat, lon = point
        self.stops = (*self.stops, Marker(lat, lon, f"Point {len(self.stops) + 1}"))
        self.last = f"Marked at {lat:.4f}, {lon:.4f}"

    def open_stop(self, marker: Marker) -> None:
        self.last = f"Marker: {marker.label or 'unnamed'}"
        toast(marker.label or "Marker")

    def clear_stops(self) -> None:
        self.stops = ()
        self.last = "No points. Click the map to mark one."

    # Terminal demos
    greeted: bool = False
    line: str = ""
    streaming: bool = False
    ticks: int = 0

    def echo_resized(self, cols: int, rows: int) -> None:
        """Fires once the terminal is on screen: the greeting is written only the first time."""
        if not self.greeted:
            self.greeted = True
            terminal_write("echo", BANNER)

    def echo_typed(self, data: str) -> None:
        for char in data:
            if char == "\r":
                reply = answer(self.line)
                self.line = ""
                terminal_write("echo", "\r\n" + reply + PROMPT)
            elif char == "\x7f" and self.line:
                self.line = self.line[:-1]
                terminal_write("echo", "\b \b")
            elif char.isprintable():
                self.line += char
                terminal_write("echo", char)

    def stream_toggle(self) -> None:
        self.streaming = not self.streaming
        if self.streaming:
            every(STREAM_EVERY_S, EmbedsState.stream_tick)
        else:
            stop_every(EmbedsState.stream_tick)

    def stream_tick(self) -> None:
        self.ticks += 1
        level, color = LEVELS[self.ticks % len(LEVELS)]
        stamp = f"\x1b[2m{self.ticks:05d}\x1b[0m"
        terminal_write("stream", f"{stamp} \x1b[{color}m{level:<5}\x1b[0m request {self.ticks * 7 % 1000} done\r\n")

    def say(self, key: str) -> None:
        """Writes to the terminal with this key (two terminals, each addressed by its own key)."""
        mark = {"left": "32", "right": "35"}[key]
        terminal_write(key, f"\x1b[{mark}m{key}\x1b[0m: hello from the app\r\n")

    def wipe(self, key: str) -> None:
        terminal_clear(key)

    def wipe_both(self) -> None:
        terminal_clear("left")
        terminal_clear("right")

    # CodeEditor demos
    source: str = demo_code.SOURCE
    language: str = "python"
    readonly: bool = False
    wrap: bool = False
    numbers: bool = True
    where: str = "Line 1, column 1"
    lint_text: str = demo_code.LINT_SAMPLE
    goto_line: int = 1
    smart_text: str = demo_code.SMART_SAMPLE

    def moved(self, cursor: CodeCursor) -> None:
        picked = f", {len(cursor.selected_text)} selected" if cursor.selected_text else ""
        self.where = f"Line {cursor.line}, column {cursor.column}{picked}"

    def saved(self, text: str) -> None:
        toast(f"Saved {len(text)} characters")

    def jump(self, line: int) -> None:
        code_goto("lint", line)

    def go(self) -> None:
        code_goto("lint", self.goto_line)

    def hover_word(self, pos: CodePosition) -> str | None:
        return demo_code.hover(self.smart_text, pos)

    def complete_word(self, pos: CodePosition, prefix: str) -> list[CodeCompletion]:
        return demo_code.complete(self.smart_text, prefix)

    def define_word(self, pos: CodePosition) -> CodeLocation | None:
        return demo_code.definition(self.smart_text, pos)
