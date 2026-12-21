"""The lazy page."""

from __future__ import annotations

from ardor import Button, Input, Stat, Text, lazy

from ...components import demo, page
from ...registry import docs
from .state import SysState

RENDERS = {"report": 0}  # how many times `report_card` ran: proof that `lazy` skipped the rest


def report_card(total: int):
    RENDERS["report"] += 1
    yield Stat("Monthly sales", f"${total:,}", delta="+12%", tone="success")


def lazy_basic(s):
    yield Input(s.effects.sys.note, label="Note (changes the state, not the card)")
    yield lazy(report_card, s.effects.sys.total)
    yield Button("Sell more", icon="plus", variant="outline", on_click=SysState.grow)
    yield Text(f"report_card ran {RENDERS['report']} time(s).", muted=True, size="sm")


@docs("effects", "lazy")
def lazy_page(s):
    yield page(
        "lazy",
        "Reuses the subtree of a function while the arguments do not change: the diff skips all of it.",
        demo(
            lazy_basic,
            "Default",
            "Type in the note: the counter does not go up. Click Sell more: it goes up once.",
            width=22,
        ),
        props={
            "fn": "The function that draws (a generator).",
            "args": "The arguments; they must be comparable by hash.",
            "key": "Optional identity.",
        },
    )
