"""The showcase theme handlers: the only way to change the look of the whole app."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from ardor import Look, set_theme


def set_app_mode(state: Any, mode: str) -> None:
    """The only way to change the showcase theme: the state `Look` and the window move together.

    It is a loose handler (runs at the root), so the `set_theme` and `ThemeToggle` demos never desync the app."""
    state.look = replace(state.look, mode=mode)
    set_theme(mode)  # ty: ignore[invalid-argument-type]


def reset_look(state: Any) -> None:
    """Resets the app `Look` to the default, keeping the mode (loose handler: runs at the root)."""
    state.look = Look(mode=state.look.mode)
