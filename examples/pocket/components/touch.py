"""The size of what a finger taps, and the row of choices made with it."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from ardor import Button, Row

TOUCH = 11  # 2.75rem, 44px


def choices(
    options: Iterable[tuple[Any, str, str | None]],
    current: Any,
    on_pick: Callable[..., Any],
    *,
    scroll: bool = False,
    key: str,
) -> Row:
    """One option among a few, as buttons: `(value, text, icon)`. `scroll` keeps them on one line that slides."""
    css = {"overflow-x": "auto", "scrollbar-width": "none"} if scroll else {}
    buttons = (
        Button(
            text,
            icon=icon,
            variant="default" if value == current else "outline",
            aria_label=f"{text}, selected" if value == current else text,
            on_click=on_pick,
            value=value,
            height=TOUCH,
            css={"flex": "none", "padding": "0 0.875rem", "border-color": "var(--input)"},
            key=f"{key}-{value}",
        )
        for value, text, icon in options
    )
    return Row(*buttons, gap=2, wrap=not scroll, css=css, key=key)
