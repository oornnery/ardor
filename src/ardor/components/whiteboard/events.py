"""What a `Whiteboard` tells the app besides its shapes (selection, view, open edit) and `whiteboard_goto`."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from typing import Any, NamedTuple

from ...effects.page import send

MIN_ZOOM, MAX_ZOOM = 0.1, 4.0  # the same limits as the page
MAX_ID = 64  # characters of a shape id


class BoardView(NamedTuple):
    """The part of a `Whiteboard` on screen: the board point at the top left corner, and the zoom (1 is 100%)."""

    x: float = 0
    y: float = 0
    zoom: float = 1


def check_view(view: Any) -> BoardView:
    """`view` as a `BoardView`: three finite numbers, the zoom inside the limits of the page."""
    ok = isinstance(view, (list, tuple)) and len(view) == 3
    if not ok or not all(isinstance(n, (int, float)) and not isinstance(n, bool) and math.isfinite(n) for n in view):
        raise ValueError(f"view must be a BoardView(x, y, zoom) of finite numbers, got {view!r:.60}")
    if not MIN_ZOOM <= view[2] <= MAX_ZOOM:
        raise ValueError(f"the zoom of a view goes from {MIN_ZOOM:g} to {MAX_ZOOM:g}, got {view[2]!r}")
    return BoardView(*view)


def selection_cleaner(ids: Sequence[str]) -> Callable[[Any], tuple[str, ...]]:
    """Validates what the page sends on `select`. A shape the app removed meanwhile is left out."""

    def clean(data: Any) -> tuple[str, ...]:
        if not isinstance(data, list) or not all(isinstance(i, str) for i in data):
            raise ValueError("invalid selection")
        chosen = set(data)
        return tuple(i for i in ids if i in chosen)

    return clean


def clean_edit(data: Any) -> bool:
    if not isinstance(data, bool):
        raise ValueError("invalid edit state")
    return data


def whiteboard_goto(key: str | int, shape_id: str) -> None:
    """Select a shape of the `Whiteboard(key=...)` (its group too) and bring it to the middle, with a smaller zoom when
    it does not fit. An open text is closed first. An id the board does not hold does nothing. Straight to the page, no
    `State`: only works inside a handler."""
    if not isinstance(shape_id, str) or not 0 < len(shape_id) <= MAX_ID:
        raise ValueError(f"whiteboard_goto: shape_id must be a text of 1 to {MAX_ID} characters, got {shape_id!r:.80}")
    send(key, "goto", shape_id)
