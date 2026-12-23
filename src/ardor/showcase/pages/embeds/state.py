"""The embeds group state: what its demos change."""

from __future__ import annotations

from ardor import (
    CodeCompletion,
    CodeCursor,
    CodeDiagnostic,
    CodeLocation,
    CodePosition,
    Field,
    Marker,
    State,
    background,
    code_goto,
    every,
    stop_every,
    terminal_clear,
    terminal_write,
    toast,
)

from . import code_editor_demo as demo_code
from .code_samples import SAMPLES
from .terminal_shell import BANNER, EXITED, PROMPT, REAL, SHELL, answer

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
        """Fires once the terminal is on screen: the real shell starts (or takes the new size); the fake greets once."""
        if REAL:
            SHELL.resize(cols, rows)
            if not SHELL.pid:
                self.shell_start()
            return
        if not self.greeted:
            self.greeted = True
            terminal_write("echo", BANNER)

    def shell_start(self) -> None:
        SHELL.start()
        background(
            SHELL.read,
            SHELL.pid,
            SHELL.fd,
            on_progress=EmbedsState.shell_output,
            on_done=EmbedsState.shell_exited,
            key="shell",
        )

    def shell_output(self, data: bytes) -> None:
        terminal_write("echo", data)

    def shell_close(self) -> None:
        SHELL.stop()  # its reader thread ends with it, so the app can exit
        demo_code.stop_server()

    def shell_exited(self, pid: int) -> None:
        SHELL.stop(pid)
        terminal_write("echo", EXITED)

    def echo_typed(self, data: str) -> None:
        if REAL:
            if not SHELL.pid:
                self.shell_start()
            else:
                SHELL.write(data)
            return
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
    source: str = SAMPLES["python"][2]
    language: str = "python"
    readonly: bool = False
    wrap: bool = False
    numbers: bool = True
    autocomplete: bool = True
    vim: bool = False
    lsp: bool = False
    lsp_picked: tuple[str, ...] = ()
    lsp_found: tuple[CodeDiagnostic, ...] = ()
    where: str = "Line 1, column 1"
    lint_text: str = demo_code.LINT_SAMPLE
    goto_line: int = 1
    smart_text: str = demo_code.SMART_SAMPLE
    lsp_text: str = demo_code.LSP_SAMPLE
    lsp_problems: tuple[CodeDiagnostic, ...] = ()

    def use_language(self, language: str) -> None:
        _label, file, sample = SAMPLES[self.language]
        demo_code.servers().close_document(file)
        self.lsp_found = ()
        if self.source == sample:  # an edited text stays
            self.source = SAMPLES[language][2]
        self.language = language
        self.lsp_picked = demo_code.servers().names(SAMPLES[language][1])

    def use_lsp(self, on: bool) -> None:
        self.lsp = on
        self.lsp_picked = demo_code.servers().names(SAMPLES[self.language][1])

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
