"""Review: a code diff (unified or side by side) with approve and request changes."""

from __future__ import annotations

from typing import Literal, cast

from ardor import Badge, Button, Card, Diff, Row, Spacer, ToggleGroup
from ardor.components.content import Tone

from ..data import AFTER, BEFORE
from ..state import Projects


def review_page(s: Projects):
    verdict = {"approved": ("Approved", "success"), "changes": ("Changes requested", "warning")}.get(s.verdict)
    with Card(
        title="Shipping with rural zip codes", description="Rafael Nogueira asked for a review of 1 file.", key="review"
    ):
        with Row(gap=3, align="center"):
            yield ToggleGroup(Projects.diff_mode, [("unified", "Unified"), ("split", "Side by side")], key="diff-mode")
            yield Spacer()
            if verdict:
                yield Badge(verdict[0], tone=cast("Tone", verdict[1]), dot=True)
            yield Button(
                "Request changes",
                icon="message-square",
                variant="outline",
                on_click=Projects.answer,
                value=False,
                key="changes",
            )
            yield Button("Approve", icon="check", on_click=Projects.answer, value=True, key="approve")
        yield Diff(
            BEFORE,
            AFTER,
            language="python",
            filename="shipping.py",
            mode=cast("Literal['unified', 'split']", s.diff_mode),
            key="diff",
        )
