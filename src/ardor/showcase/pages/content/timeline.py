"""The Timeline page."""

from __future__ import annotations

from ardor import Timeline

from ...components import demo, page
from ...registry import docs


def timeline_basic():
    yield Timeline(
        [
            ("Order confirmed", "Payment approved on the card.", "09:12"),
            ("Picking", "The warehouse picked the 3 items.", "10:40"),
            ("Shipped", "Tracking code TRK123456789.", "14:05"),
            ("Delivered", "Received by Ann Smith.", "Yesterday, 16:30"),
        ]
    )


def timeline_short():
    yield Timeline([("Account created", "", "03/12"), ("First project", "", "03/14"), ("Pro plan", "", "04/02")])


def timeline_tones():
    yield Timeline(
        [
            ("Build finished", "42 tests passed.", "10:02", {"icon": "check", "tone": "success"}),
            (
                "Slowness warning",
                "The images step took 3 min.",
                "10:05",
                {"icon": "triangle-alert", "tone": "warning"},
            ),
            ("Production deploy", "Version 0.0.22.", "10:09", {"icon": "rocket", "tone": "info"}),
            (
                "Healthcheck failed",
                "Rolled back to the previous version.",
                "10:11",
                {"icon": "x", "tone": "destructive"},
            ),
        ]
    )


@docs("content", "Timeline")
def timeline_page(s):
    yield page(
        "Timeline",
        "Events in order, each with a title, text and time.",
        demo(timeline_basic, "Default", "`items` is a list of `(title, text, time)`.", width=30),
        demo(timeline_short, "Title and date only", "Empty text makes the event leaner.", width=30),
        demo(
            timeline_tones,
            "Icon and tone",
            'A 4th item `{"icon":, "tone":}` (success, warning, info, destructive).',
            width=30,
        ),
        props={
            "items": 'List of `(title, text, time)` (text and time optional), with a 4th item `{"icon": name, '
            '"tone": tone}` or a dict `{"title":, "text":, "time":, "icon":, "tone":}`.'
        },
    )
