"""The Home page: what ardor is, how to install it and a card per group."""

from __future__ import annotations

from ardor import Button, Card, Code, Column, Grid, Heading, Link, Row, Text

from ..components import READING, intro, prose
from ..registry import DOCS, GROUPS, ordered
from ..state import Showcase

INSTALL = """pip install pyardor
uvx --from pyardor demo"""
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
CARD_LINKS = 8  # links on a group card; the rest is a "+N"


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
            for d in docs[:CARD_LINKS]:
                yield Link(d.name, to=d.slug, key=d.slug)
            if len(docs) > CARD_LINKS:
                yield Text(f"+{len(docs) - CARD_LINKS}", muted=True, size="sm")


def home(s):
    first = ordered()[0].slug if DOCS else "settings"
    with Column(gap=8, css=READING, key="home"):
        yield from intro(
            "ardor",
            "Desktop UI in Python with the look of shadcn/ui. State and logic stay in Python; the window only draws.",
        )
        with Row(gap=2, wrap=True):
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
