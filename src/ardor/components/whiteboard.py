"""Whiteboard: infinite whiteboard to draw shapes, arrows, freehand strokes, text and notes.

The shapes live in the app state (a tuple of `Shape`). The page edits locally (move, resize, undo,
pan and zoom do not go through Python) and sends the whole list on pointer release; Python validates everything.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any, Literal

from ..icons import icon_svg
from ..tree import UNSET, Node, bind
from ._validate import _clean_handler

type Handler = Callable[..., Any]
type ShapeType = Literal["rect", "ellipse", "diamond", "line", "arrow", "pen", "text", "note"]
type Tool = Literal["select", "hand", "rect", "ellipse", "diamond", "line", "arrow", "pen", "text", "note", "eraser"]

SHAPE_TYPES = ("rect", "ellipse", "diamond", "line", "arrow", "pen", "text", "note")
TOOLS = ("select", "hand", "rect", "ellipse", "diamond", "line", "arrow", "pen", "text", "note", "eraser")
COLORS = ("default", "primary", "destructive", "success", "warning", "info")
MAX_SHAPES = 2000  # shapes on the board
MAX_POINTS = 2000  # points of a freehand stroke
MAX_TOTAL_POINTS = 200_000  # points of all strokes on the board together
MAX_TEXT = 2000  # characters of a shape text
MAX_ID = 64  # characters of the id
MAX_COORD = 1_000_000  # limit of each coordinate and size, in board units
FIELDS = frozenset({"id", "type", "x", "y", "w", "h", "points", "text", "color", "fill"})
ICONS = {
    "select": "mouse-pointer-2",
    "hand": "hand",
    "rect": "square",
    "ellipse": "circle",
    "diamond": "diamond",
    "line": "minus",
    "arrow": "arrow-up-right",
    "pen": "pencil",
    "text": "type",
    "note": "sticky-note",
    "eraser": "eraser",
    "undo": "undo-2",
    "redo": "redo-2",
    "plus": "plus",
    "fit": "maximize",
    "fill": "paint-bucket",
}


def _number(value: Any, name: str) -> int | float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    if abs(value) > MAX_COORD:  # before isfinite: `math.isfinite(10**400)` overflows
        raise ValueError(f"{name} outside the limit of ±{MAX_COORD}")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return value


@dataclass(frozen=True, slots=True)
class Shape:
    """A `Whiteboard` shape. `id` is unique on the board; `type` is one of `SHAPE_TYPES`.

    `x`, `y` is the top-left corner (for `line` and `arrow`, the start; `w`, `h` reaches the end and can be
    negative). `points` only exists on the freehand stroke (`pen`) and is relative to `x`, `y`. `color` is a theme token
    (`COLORS`); `fill` fills rectangle, ellipse and diamond. `text` shows inside the shape (never HTML).
    """

    id: str
    type: ShapeType
    x: float = 0
    y: float = 0
    w: float = 0
    h: float = 0
    points: tuple[tuple[float, float], ...] = ()
    text: str = ""
    color: str = "default"
    fill: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not 0 < len(self.id) <= MAX_ID:
            raise ValueError(f"shape id must be a text of 1 to {MAX_ID} characters")
        if self.type not in SHAPE_TYPES:
            raise ValueError(f"unknown type {self.type!r}; use {', '.join(SHAPE_TYPES)}")
        if self.color not in COLORS:
            raise ValueError(f"unknown color {self.color!r}; use {', '.join(COLORS)}")
        if not isinstance(self.text, str) or len(self.text) > MAX_TEXT:
            raise ValueError(f"text must have at most {MAX_TEXT} characters")
        if not isinstance(self.fill, bool):
            raise ValueError("fill must be true or false")
        for name in ("x", "y", "w", "h"):
            _number(getattr(self, name), name)
        if not isinstance(self.points, (list, tuple)) or len(self.points) > MAX_POINTS:
            raise ValueError(f"points must be a list of up to {MAX_POINTS} points")
        if self.points and self.type != "pen":
            raise ValueError("only the freehand stroke (pen) has points")
        pairs = []
        for point in self.points:
            if not isinstance(point, (list, tuple)) or len(point) != 2:
                raise ValueError("each point is an (x, y) pair")
            pairs.append((_number(point[0], "ponto x"), _number(point[1], "ponto y")))
        object.__setattr__(self, "points", tuple(pairs))

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "type": self.type,
            "x": self.x,
            "y": self.y,
            "w": self.w,
            "h": self.h,
            "points": [list(p) for p in self.points],
            "text": self.text,
            "color": self.color,
            "fill": self.fill,
        }


def _check_all(shapes: Iterable[Any]) -> tuple[Shape, ...]:
    items = tuple(shapes)
    if len(items) > MAX_SHAPES:
        raise ValueError(f"the board accepts up to {MAX_SHAPES} shapes")
    if not all(isinstance(s, Shape) for s in items):
        raise ValueError("the board only holds `Shape`")
    if len({s.id for s in items}) != len(items):
        raise ValueError("shape `id`s must be unique")
    if sum(len(s.points) for s in items) > MAX_TOTAL_POINTS:
        raise ValueError(f"the board accepts up to {MAX_TOTAL_POINTS} stroke points in total")
    return items


def _clean_shapes(data: Any) -> tuple[Shape, ...]:
    """What the page sent (list of dicts) as a tuple of `Shape`; `ValueError` if anything is invalid."""
    if not isinstance(data, (list, tuple)) or len(data) > MAX_SHAPES:
        raise ValueError("invalid shape list")
    items: list[Shape] = []
    points = 0
    for raw in data:
        if not isinstance(raw, dict) or not set(raw) <= FIELDS:
            raise ValueError("invalid shape")
        try:
            items.append(Shape(**raw))
        except TypeError as exc:  # missing field (`id` or `type`)
            raise ValueError("invalid shape") from exc
        points += len(items[-1].points)
        if points > MAX_TOTAL_POINTS:  # refuse early, without validating the rest
            raise ValueError(f"the board accepts up to {MAX_TOTAL_POINTS} stroke points in total")
    return _check_all(items)


class Whiteboard(Node):
    """Infinite whiteboard: toolbar, colors, pan and zoom, selection, undo and text editing.

    `Whiteboard(Board.shapes)` binds the `Shape` tuple to a state field and writes on its own; `Whiteboard(shapes,
    on_change=Board.draw)` calls `draw(state, shapes)` instead. The page sends the whole list on pointer release,
    already validated (`ValueError` rejects the change). `tool` is the starting tool (`TOOLS`); `readonly=True` only
    allows pan and zoom; `grid=False` removes the dot grid; `height` is the board height. Shortcuts: V hand H, R, O,
    D, L, A, P, T, N, E; Delete erases, Ctrl+D duplicates, Ctrl+A all, arrows move, Ctrl+Z undoes, Esc goes back to
    select.
    """

    kind = "whiteboard"

    def __init__(
        self,
        shapes: Any = (),
        *,
        on_change: Handler | None = None,
        tool: Tool = "select",
        readonly: bool = False,
        grid: bool = True,
        height: int | str = "30rem",
        label: str = "Whiteboard",
        value: Any = UNSET,
        **props: Any,
    ) -> None:
        if tool not in TOOLS:
            raise ValueError(f"unknown tool {tool!r}; use {', '.join(TOOLS)}")
        current, setter = bind(shapes, kind="Whiteboard")
        items = _check_all(current or ())
        super().__init__(
            shapes=[s.to_json() for s in items],
            tool=tool,
            readonly=True if readonly else None,
            grid=grid,
            height=height,
            label=label,
            icons={name: icon_svg(icon) for name, icon in ICONS.items()},
            **props,
        )
        self.on(
            "change",
            on_change or _clean_handler(_clean_shapes, setter),
            value,
            clean=_clean_shapes if on_change else None,
        )
