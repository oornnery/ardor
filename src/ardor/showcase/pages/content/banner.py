"""The Banner page."""

from __future__ import annotations

from ardor import Banner, Button, Column

from ...components import demo, page
from ...registry import docs
from .state import ContentState


def banner_closable(s):
    if s.content.banner_open:
        yield Banner(
            "New version available: 0.0.14 brings themes and shortcuts.",
            tone="info", icon="sparkles", on_close=ContentState.close_banner, width="100%",
        )  # fmt: skip
    else:
        yield Button("Show the notice again", variant="outline", size="sm", on_click=ContentState.reopen_banner)


def banner_tones():
    with Column(gap=2, width="100%"):
        yield Banner("Maintenance scheduled for Sunday at 3 am.", tone="warning", icon="wrench")
        yield Banner("You are in the test environment.", tone="default", icon="flask-conical")
        yield Banner("No connection to the server.", tone="destructive", icon="wifi-off")


@docs("content", "Banner")
def banner_page(s):
    yield page(
        "Banner",
        "A notice strip at the top of the page, with the `Alert` tone. With `on_close` the user can dismiss it.",
        demo(
            banner_closable,
            "Dismissible",
            "`on_close` shows the X; the state decides whether the banner exists.",
            width=40,
        ),
        demo(banner_tones, "Tones", width=40),
        props={
            "text": "The message.",
            "tone": "`default`, `info`, `success`, `warning` or `destructive`.",
            "icon": "Lucide icon on the left.",
            "on_close": "Handler of the close button; without it the button does not show.",
        },
    )
