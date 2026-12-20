"""The Kbd page."""

from __future__ import annotations

from ardor import Kbd, Row, Text

from ...components import demo, page
from ...registry import docs


def kbd_basic():
    with Row(gap=2):
        yield Kbd("Esc")
        yield Kbd("Enter")
        yield Kbd("Tab")


def kbd_combo():
    with Row(gap=4):
        yield Kbd("Ctrl+K")
        yield Kbd("Ctrl+Shift+P")
        yield Kbd("Alt+←")


def kbd_inline():
    with Row(gap=2):
        yield Text("To search, press")
        yield Kbd("Ctrl+K")
        yield Text("on any screen.")


@docs("content", "Kbd")
def kbd_page(s):
    yield page(
        "Kbd",
        "A key or keyboard shortcut, styled like a real key.",
        demo(kbd_basic, "Keys"),
        demo(kbd_combo, "Shortcuts", "Write the combination as one text."),
        demo(kbd_inline, "Mid-sentence"),
        props={"text": 'The key or combination (`"Ctrl+K"`).'},
    )
