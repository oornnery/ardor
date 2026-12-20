"""The fixed pages: Home and Settings (Themes and Shortcuts are floating, in shell.py)."""

from __future__ import annotations

from ardor import (
    Button,
    Card,
    Code,
    Column,
    Grid,
    Heading,
    Link,
    Row,
    Switch,
    Text,
    ToggleGroup,
)

from .kit import READING, DemoUi, prose
from .registry import DOCS, GROUPS, ordered
from .state import Showcase

INSTALL = """uv sync --extra qt
uvx --from "pyardor[qt]" ardor-demo"""
HELLO = """from ardor import App, Button, Column, State, Text


class Counter(State):
    count: int = 0

    def inc(self) -> None:
        self.count += 1


def view(s: Counter):
    with Column(align="center"):
        yield Text(str(s.count), size="xl")
        yield Button("Add", on_click=Counter.inc)


App(Counter(), view, title="Counter").run()"""


def intro(title: str, description: str):
    with Column(gap=2, key="intro"):
        yield Heading(title, level=1)
        yield prose(description, size="base")


# ---------------------------------------------------------------- Home


def group_card(key: str):
    group = GROUPS[key]
    docs = ordered(key)
    with Card(
        title=group.title, description=group.blurb, icon=group.icon, meta=f"{len(docs)} of {len(group.names)}", key=key
    ):
        if not docs:
            yield Text("The pages for this group are coming soon.", muted=True, size="sm")
            return
        with Row(wrap=True, gap=3):
            for d in docs[:8]:
                yield Link(d.name, to=d.slug, key=d.slug)
            if len(docs) > 8:
                yield Text(f"+{len(docs) - 8}", muted=True, size="sm")


def home(s):
    first = ordered()[0].slug if DOCS else "settings"
    with Column(gap=8, css=READING, key="home"):
        yield from intro(
            "ardor",
            "Desktop UI in Python with the look of shadcn/ui. State and logic stay in Python; the window only draws.",
        )
        with Row(gap=2):
            yield Button("Browse the components", icon_right="arrow-right", to=first)
            yield Button("Customize the theme", variant="outline", icon="palette", on_click=Showcase.open_themes)
        with Column(gap=3):
            yield Heading("Installation", level=2)
            yield Text("Needs Python 3.14 or newer. On Linux the window uses Qt.", muted=True, size="sm")
            yield Code(INSTALL, lang="bash")
        with Column(gap=3):
            yield Heading("A whole app", level=2)
            yield prose("A frozen state, a view with `yield` and handlers: no JavaScript.")
            yield Code(HELLO, lang="python")
        with Column(gap=3):
            yield Heading("Components", level=2)
            with Grid(min_cell=64, gap=4):
                for key in GROUPS:
                    yield group_card(key)


# ---------------------------------------------------------------- Settings


def settings(s):
    with Column(gap=8, css=READING, key="settings"):
        yield from intro("Settings", "Preferences for this showcase. They last until the window closes.")
        with Card(title="Demos", description="How the examples appear.", key="demos"):
            yield ToggleGroup(
                DemoUi.default_tab,
                [("preview", "Preview", "eye"), ("code", "Code", "code")],
                label="Starting tab of each demo",
                on_change=DemoUi.set_default_tab,
            )
            yield Switch(
                DemoUi.show_import,
                "Show the import line",
                description="The from ardor import ... line at the top of each page.",
            )
            yield Switch(
                DemoUi.show_props,
                "Show the props table",
                description="Name, type and default, read from the signature.",
            )
