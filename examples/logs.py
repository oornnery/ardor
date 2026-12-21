"""Log reader: opens a file, filters by level and text, and follows the file as it grows.

    uv run python examples/logs.py            # opens a demo log that grows on its own
    uv run python examples/logs.py app.log    # opens your own file

Second real app of the lib (the first is the dashboard): built only with ready-made components, no JS or Html.
"""

from __future__ import annotations

import argparse
import random
import re
import tempfile
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from ardor import (
    App,
    Badge,
    Button,
    Card,
    Column,
    CommandPalette,
    Empty,
    Header,
    Input,
    MenuItem,
    MenuSeparator,
    NavItem,
    Page,
    Resizable,
    Row,
    Separator,
    Sidebar,
    SidebarTrigger,
    Spacer,
    State,
    StatusBar,
    Switch,
    Text,
    ThemeToggle,
    copy,
    every,
    focus,
    open_file,
    set_theme,
    stop_every,
    toast,
)
from ardor.components.content import Code, Tone
from ardor.components.data import Table, TableColumn
from ardor.components.form import ToggleGroup

LEVELS = ("DEBUG", "INFO", "WARN", "ERROR")
TONE: dict[str, Tone] = {"DEBUG": "secondary", "INFO": "info", "WARN": "warning", "ERROR": "destructive"}
LINE = re.compile(r"^(\S+ \S+)\s+(DEBUG|INFO|WARN|ERROR)\s+([\w.-]+):\s?(.*)$")
TAIL_SECONDS = 1.0
MAX_LINES = 50_000  # shortcut: keeps only the last 50,000 lines in memory; for larger logs, read on demand

COLUMNS = [
    TableColumn("n", "#", width="48px", align="right"),
    TableColumn("time", "Time", width="150px"),
    TableColumn("level", "Level", width="70px"),
    TableColumn("source", "Source", width="80px"),
    TableColumn("message", "Message"),
]


@dataclass(frozen=True)
class Entry:
    n: int
    time: str
    level: str
    source: str
    message: str


def parse(text: str, start: int) -> list[Entry]:
    """Lines outside the format become INFO with no time (stack traces, prints)."""
    out = []
    for offset, raw in enumerate(text.splitlines()):
        if not raw.strip():
            continue
        m = LINE.match(raw)
        time, level, source, message = m.groups() if m else ("", "INFO", "-", raw)
        out.append(Entry(start + offset, time, level, source, message))
    return out


# ------------------------------------------------------------------ demo


SOURCES = ("api", "db", "worker", "auth", "cache")
MESSAGES = {
    "DEBUG": ("cache hit key=user:{n}", "prepared query in {n} µs"),
    "INFO": ("GET /api/hosts 200 in {n} ms", "job {n} done", "user {n} signed in"),
    "WARN": ("slow response: {n} ms", "queue has {n} pending items"),
    "ERROR": ("timeout talking to db after {n} ms", "failed to write file {n}.json"),
}


def _demo_line() -> str:
    level = random.choices(LEVELS, weights=(3, 10, 2, 1))[0]
    message = random.choice(MESSAGES[level]).format(n=random.randint(1, 9999))
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return f"{stamp} {level:<5} {random.choice(SOURCES)}: {message}\n"


def _append_demo_lines(path: str, count: int) -> None:
    with open(path, "a", encoding="utf-8") as fh:
        fh.writelines(_demo_line() for _ in range(count))


def demo_file() -> str:
    path = Path(tempfile.gettempdir()) / "ardor-demo.log"
    path.write_text("".join(_demo_line() for _ in range(400)), encoding="utf-8")
    return str(path)


# ------------------------------------------------------------------ state


class LogView(State):
    path: str = ""
    entries: tuple[Entry, ...] = ()
    offset: int = 0  # bytes already read from the file
    query: str = ""
    levels: tuple[str, ...] = LEVELS
    follow: bool = True
    demo: bool = False
    selected: int | None = None
    dark: bool = False
    counts: dict[str, int] = field(default_factory=dict)
    page: str = "logs"
    collapsed: bool = False
    palette: bool = False

    # --------------------------------------------------------- file

    def start(self) -> None:
        if self.path:
            self.load(self.path)
        if self.follow:
            every(TAIL_SECONDS, LogView.tail)

    def load(self, path: str) -> None:
        try:
            data = Path(path).read_bytes()
        except OSError as exc:
            toast("Could not open the file", tone="destructive", description=str(exc))
            return
        entries = parse(data.decode("utf-8", errors="replace"), 1)[-MAX_LINES:]
        self.path, self.offset, self.selected = path, len(data), None
        self.entries = tuple(entries)
        self.counts = dict(Counter(e.level for e in entries))

    def ask_open(self) -> None:
        open_file(LogView.opened, types=("Logs (*.log;*.txt)", "All (*.*)"))

    def opened(self, paths: tuple[str, ...]) -> None:
        if paths:
            self.demo = False
            self.load(paths[0])

    def tail(self) -> None:
        """Reads only what was added to the file since the last read."""
        if not self.path:
            return
        if self.demo:
            _append_demo_lines(self.path, random.randint(0, 3))
        try:
            with open(self.path, "rb") as fh:
                size = fh.seek(0, 2)
                if size < self.offset:  # the file was truncated or rotated: reread from the start
                    self.load(self.path)
                    return
                fh.seek(self.offset)
                chunk = fh.read()
        except OSError:
            return
        if not chunk:
            return
        new = parse(chunk.decode("utf-8", errors="replace"), (self.entries[-1].n + 1) if self.entries else 1)
        self.offset += len(chunk)
        self.entries = (self.entries + tuple(new))[-MAX_LINES:]
        counts = Counter(self.counts)
        counts.update(e.level for e in new)
        self.counts = dict(counts)

    def set_follow(self, on: bool) -> None:
        self.follow = on
        if on:
            every(TAIL_SECONDS, LogView.tail)
        else:
            stop_every(LogView.tail)

    # --------------------------------------------------------- selection and actions

    def pick(self, row: dict) -> None:
        self.selected = row["n"]

    def clear_selection(self) -> None:
        self.selected = None

    def copy_line(self) -> None:
        entry = self.entry()
        if entry:
            copy(f"{entry.time} {entry.level} {entry.source}: {entry.message}".strip())
            toast("Line copied")

    def search(self) -> None:
        self.page = "logs"
        focus("search")

    def go(self, page: str) -> None:
        self.page = page

    def toggle_sidebar(self) -> None:
        self.collapsed = not self.collapsed

    def open_palette(self) -> None:
        self.palette = True

    def toggle_dark(self) -> None:
        self.set_dark(not self.dark)

    def toggle_follow(self) -> None:
        self.set_follow(not self.follow)

    def set_dark(self, dark: bool) -> None:
        self.dark = dark
        set_theme("dark" if dark else "light")

    def entry(self) -> Entry | None:
        if self.selected is None:
            return None
        return next((e for e in reversed(self.entries) if e.n == self.selected), None)

    def visible(self) -> list[Entry]:
        q = self.query.casefold()
        return [e for e in self.entries if e.level in self.levels and (not q or q in e.message.casefold())]


# ------------------------------------------------------------------ view


def filters(s: LogView):
    with Row(gap=3):
        yield Input(LogView.query, placeholder="Search the message", icon="search", key="search", grow=True)
        yield ToggleGroup(
            LogView.levels,
            [(lv, f"{lv.title()} {s.counts.get(lv, 0)}") for lv in LEVELS],
            multi=True,
            key="levels",
        )


def detail(s: LogView):
    entry = s.entry()
    if entry is None:
        yield Empty(icon="mouse-pointer-click", title="No line selected", description="Click a line to see it here.")
        return
    with Card(title=f"Line {entry.n}", description=entry.time or "no time", key="detail"):
        with Row(gap=2):
            yield Badge(entry.level.title(), tone=TONE[entry.level])
            yield Text(entry.source, muted=True)
        yield Code(entry.message, key="message")
        with Row(justify="end"):
            yield Button("Close", variant="ghost", on_click=LogView.clear_selection)
            yield Button("Copy", icon="copy", variant="outline", on_click=LogView.copy_line)


def logs_page(s: LogView, rows: list[dict]):
    yield filters(s)
    with Resizable(sizes=(68, 32), minimum=(40, 15), grow=True):
        yield Table(
            tuple(rows),
            COLUMNS,
            on_pick=LogView.pick,
            row_height=36,
            empty="Nothing matches these filters",
            grow=True,
            key="table",
        )
        with Column(pad=4, key="side"):
            yield detail(s)


def settings_page(s: LogView):
    with Card(title="Preferences", description="Last only while the app is open."):
        yield Switch(s.follow, "Follow the file (reads new lines every second)", on_change=LogView.set_follow)
    with Card(title="File"):
        yield Text(s.path or "none", muted=True)
        with Row(justify="end"):
            yield Button("Open another", icon="folder-open", variant="outline", on_click=LogView.ask_open)


def palette(s: LogView):
    yield CommandPalette(
        open=LogView.palette,
        placeholder="Search commands...",
        items=[
            MenuItem("Logs", LogView.go, value="logs", icon="scroll-text"),
            MenuItem("Settings", LogView.go, value="settings", icon="settings"),
            MenuSeparator(),
            MenuItem("Open file", LogView.ask_open, icon="folder-open", shortcut="Ctrl+O"),
            MenuItem("Search the message", LogView.search, icon="search", shortcut="Ctrl+F"),
            MenuItem(
                "Stop following" if s.follow else "Follow the file",
                LogView.toggle_follow,
                icon="pause" if s.follow else "play",
            ),
            MenuItem(
                "Light theme" if s.dark else "Dark theme", LogView.toggle_dark, icon="sun-moon", shortcut="Ctrl+D"
            ),
            MenuItem("Collapse sidebar", LogView.toggle_sidebar, icon="panel-left", shortcut="Ctrl+B"),
        ],
    )


def view(s: LogView):
    rows = [vars(e) for e in s.visible()]
    with Column(gap=0, grow=True):
        with Row(gap=0, grow=True, align="stretch"):
            with Sidebar(title="Log reader", collapsed=s.collapsed):
                yield NavItem("Logs", icon="scroll-text", active=s.page == "logs", on_click=LogView.go, value="logs")
                yield Spacer()
                yield NavItem(
                    "Settings", icon="settings", active=s.page == "settings", on_click=LogView.go, value="settings"
                )
            with Page(gap=4):
                title = (Path(s.path).name if s.path else "Logs") if s.page == "logs" else "Settings"
                with Header():
                    yield SidebarTrigger(LogView.collapsed)
                    yield Separator(orientation="vertical", height=4)
                    yield Text(title, weight="semibold")
                    yield Spacer()
                    yield Button(
                        icon="search", on_click=LogView.open_palette, variant="ghost", tooltip="Commands (Ctrl+K)"
                    )
                    yield ThemeToggle(LogView.dark)
                    yield Button("Open", icon="folder-open", variant="outline", on_click=LogView.ask_open)
                if s.page == "logs":
                    yield logs_page(s, rows)
                else:
                    yield settings_page(s)
        with StatusBar():
            yield Text(f"{len(s.entries)} lines", size="xs", muted=True)
            yield Text(f"{len(rows)} visible", size="xs", muted=True)
            yield Spacer()
            yield Text("following" if s.follow else "paused", size="xs", muted=True)
    yield palette(s)


def main() -> None:
    # only the bare argument is the file; the lib's options with a value (--screenshot X) do not count
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("path", nargs="?")
    for option in ("--screenshot", "--size", "--port", "--smoke"):
        parser.add_argument(option)
    args, _ = parser.parse_known_args()
    path, demo = (args.path, False) if args.path else (demo_file(), True)
    App(
        LogView(path=path, demo=demo),
        view,
        title="Log reader",
        theme="light",
        on_start=LogView.start,
        keys={
            "ctrl+o": LogView.ask_open,
            "ctrl+f": LogView.search,
            "ctrl+b": LogView.toggle_sidebar,
            "ctrl+d": LogView.toggle_dark,
            "escape": LogView.clear_selection,
        },
    ).run()


if __name__ == "__main__":
    main()
