"""Whiteboard connectors: where the ends of a line or an arrow sit when they are attached to shapes.

The page does the same arithmetic while you drag; this is for boards built in Python (`snap_connectors`).
"""

from __future__ import annotations

import math
from dataclasses import replace

from .whiteboard import LINEAR, UNANCHORED, Shape

Point = tuple[float, float]
_NORMS = {"ellipse": math.hypot, "diamond": lambda u, v: u + v}  # the other shapes are boxes: max(u, v)


def _center(s: Shape) -> Point:
    return s.x + s.w / 2, s.y + s.h / 2


def _anchor(s: Shape, toward: Point) -> Point:
    """The point of the border of `s` on the line from its centre to `toward` (`toward` itself when inside)."""
    (cx, cy), (tx, ty) = _center(s), toward
    u, v = abs(tx - cx) / max(abs(s.w) / 2, 0.5), abs(ty - cy) / max(abs(s.h) / 2, 0.5)
    norm = _NORMS.get(s.type, max)(u, v)
    k = 1 / norm if norm > 1 else 1
    return round(cx + (tx - cx) * k, 2), round(cy + (ty - cy) * k, 2)


def snap_connectors(shapes: tuple[Shape, ...]) -> tuple[Shape, ...]:
    """Moves the attached ends of lines and arrows onto the border of the shapes they point at.

    The end looks from the shape toward the other end (or toward the other shape's centre). The page keeps
    this up to date while the user edits; use it on boards written in code so `x`, `y`, `w`, `h` agree.
    """
    by_id = {s.id: s for s in shapes if s.type not in UNANCHORED}
    out = []
    for s in shapes:
        a, b = by_id.get(s.start), by_id.get(s.end)
        if s.type not in LINEAR or not (a or b):
            out.append(s)
            continue
        free_a, free_b = (s.x, s.y), (s.x + s.w, s.y + s.h)
        pa = _anchor(a, _center(b) if b else free_b) if a else free_a
        pb = _anchor(b, _center(a) if a else free_a) if b else free_b
        out.append(replace(s, x=pa[0], y=pa[1], w=pb[0] - pa[0], h=pb[1] - pa[1]))
    return tuple(out)
