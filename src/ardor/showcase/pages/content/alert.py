"""The Alert page."""

from __future__ import annotations

from ardor import Alert, Button, Column

from ...components import demo, page
from ...registry import docs
from .state import ContentState


def alert_tones():
    with Column(gap=3, width="100%"):
        yield Alert("All good", "Yesterday's backup finished with no errors.", tone="success", icon="circle-check")
        yield Alert("New version", "0.0.14 is now available to install.", tone="info", icon="info")
        yield Alert(
            "Almost out of space", "4% of the disk is left; clear old files.", tone="warning", icon="triangle-alert"
        )
        yield Alert("Payment failed", "The card ending in 4242 was declined.", tone="destructive", icon="circle-x")


def alert_basic():
    yield Alert("Tip", "Press Ctrl+K to search on any screen.", icon="lightbulb")


def alert_closable(s):
    if s.content.alert_open:
        yield Alert(
            "Invite sent", "Ann will get the link by email.", tone="info", icon="info",
            on_close=ContentState.close_alert, key="alert-close",
        )  # fmt: skip
    else:
        yield Button("Show again", variant="outline", size="sm", on_click=ContentState.reopen_alert)


def alert_markup():
    yield Alert("Use `uv sync`", "Installs the **project** dependencies; see the [docs](https://docs.astral.sh/uv/).")


def alert_title_only():
    yield Alert(text="Your changes were saved.", tone="success", icon="check")


@docs("content", "Alert")
def alert_page(s):
    yield page(
        "Alert",
        "A fixed notice inside the page, with a tone and an icon. For a notice that disappears by itself, use `toast`.",
        demo(alert_tones, "Tones", "`tone` picks the color; `icon` the drawing.", width=34),
        demo(alert_basic, "Default", width=34),
        demo(alert_title_only, "Text only", width=34),
        demo(
            alert_closable,
            "With a close button",
            "`on_close=` shows the ×; the handler decides what goes away.",
            width=34,
        ),
        demo(
            alert_markup,
            "Inline markup",
            "Title and text accept `code`, **bold**, *italic* and links.",
            width=34,
        ),
        props={
            "title": "The first line, highlighted.",
            "text": "The explanation.",
            "tone": "`default`, `info`, `success`, `warning` or `destructive`.",
            "icon": "Lucide icon on the left.",
            "on_close": "Handler of the × button; without it the notice has no button.",
            "close_label": "Button name for screen readers (default: Close notice).",
        },
    )
