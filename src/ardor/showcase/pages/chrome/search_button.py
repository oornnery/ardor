"""The SearchButton page."""

from __future__ import annotations

from ardor import Row, SearchButton, Text

from ...components import demo, page
from ...registry import docs
from .state import ChromeState


def search_basic(s):
    yield SearchButton("Search components...", width=64)


def search_handler(s):
    with Row(gap=3, align="center"):
        yield SearchButton("Search orders", shortcut="ctrl+j", on_click=ChromeState.search, width=64)
        yield Text(f"{s.chrome.searches} searches", muted=True, size="sm")


@docs("chrome", "SearchButton")
def search_button(s):
    yield page(
        "SearchButton",
        "The fake search field in the header, with the shortcut as chips. Clicking opens the `CommandPalette`.",
        demo(
            search_basic,
            "Default",
            "Without `on_click`, it opens the `CommandPalette` mounted on screen (the showcase search).",
        ),
        demo(
            search_handler, "With a handler", "With `on_click`, the action is yours; `shortcut` only changes the chips."
        ),
        props={
            "text": "The field text.",
            "on_click": "Handler instead of opening the palette.",
            "value": "What the handler receives.",
            "shortcut": "The shortcut chips, like `ctrl+k`.",
            "width": 'The width: a scale number (64 = 16rem) or CSS (`"16rem"`, `"100%"`). Without it, 14rem.',
        },
    )
