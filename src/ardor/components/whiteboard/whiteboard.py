"""Whiteboard: infinite whiteboard to draw shapes, connectors, freehand strokes, text, notes, frames, images,
Markdown, file cards and embedded components.

The shapes live in the app state (a tuple of `Shape`; the tuple order is the layer order, last on top). The page edits
locally (move, resize, undo, pan and zoom do not go through Python) and on pointer release sends what changed:
the ids in order, plus the shapes that are new and, for the others, only the fields that changed. Python rebuilds the
list from its own shapes and validates the result.

The `Shape` model, for readers of the board data (export and the like):

    id: str                     unique, 1 to MAX_ID characters
    type: ShapeType             rect ellipse diamond line arrow pen text note frame image markdown file embed
    x, y, w, h: float           box; line and arrow start at x, y and `w`, `h` reaches the end (can be negative)
    points: ((x, y), ...)       pen only, relative to x, y
    text: str                   label of a shape, title of a frame, source of a markdown, name or path of a file
    color: str                  a theme token of COLORS
    fill: bool                  fills rect, ellipse and diamond
    src: str                    image only: `data:image/...`, outbound http(s) or a `media_url()`, as `Image` checks;
                                a local file from the page only when the board already holds it
    start, end: str             line and arrow only: id of the shape the end is attached to, "" when free
    group: str                  group id, "" when alone
    embed: str                  embed only: key of the child of the `Whiteboard` drawn inside the box
    locked: bool                cannot be moved, edited or erased; still selectable in the layers panel
    hidden: bool                not drawn
"""

from __future__ import annotations

import math
from collections.abc import Callable, Collection, Iterable
from dataclasses import dataclass, fields, replace
from typing import Any, Literal, get_args

from ...icons import icon_svg
from ...l10n import pick
from ...transport.web import MAX_BODY
from ...tree import UNSET, Node, bind
from .._validate import _clean_handler
from ..blocks.wire import late_order
from ..content import _image_src
from ..markdown import render_markdown
from .events import MAX_ID, BoardView, check_view, clean_edit, selection_cleaner

type Handler = Callable[..., Any]
type ShapeType = Literal[
    "rect", "ellipse", "diamond", "line", "arrow", "pen", "text", "note", "frame", "image", "markdown", "file", "embed"
]
type Tool = Literal[
    "select",
    "hand",
    "rect",
    "ellipse",
    "diamond",
    "line",
    "arrow",
    "pen",
    "text",
    "note",
    "frame",
    "markdown",
    "eraser",
]

SHAPE_TYPES: tuple[str, ...] = get_args(ShapeType.__value__)
TOOLS: tuple[str, ...] = get_args(Tool.__value__)
LINEAR = ("line", "arrow")  # the types whose ends attach to shapes
UNANCHORED = ("line", "arrow", "pen")  # the types an end cannot attach to
COLORS = ("default", "primary", "destructive", "success", "warning", "info")
MAX_SHAPES = 2000  # shapes on the board
MAX_POINTS = 2000  # points of a freehand stroke
MAX_TOTAL_POINTS = 200_000  # points of all strokes on the board together
MAX_TEXT = 2000  # characters of a shape text
MAX_EMBED = 64  # characters of an embed key
BODY_SPARE = 8_000  # bytes of a change besides its id list and its shapes: the event envelope and the other fields
# One `src` must fit in a web request (`MAX_BODY`) next to the longest id list the board can have.
MAX_SRC = MAX_BODY - MAX_SHAPES * (MAX_ID + 4) - BODY_SPARE  # characters of one `src` (a base64 `data:` URL)
MAX_IMAGE_BYTES = (MAX_SRC - 100) * 3 // 4  # an image the page accepts (paste or drop), before the base64
MAX_HELD_SRC = 2_000_000 * 4 // 3 + 100  # a `src` the app itself may hold (boards saved before the page cap)
MAX_TOTAL_SRC = 5 * MAX_HELD_SRC  # characters of all the `src` on the board together
REMOTE_SRC = ("data:", "http://", "https://")  # the `src` a page may bring; anything else is a local file
MAX_COORD = 1_000_000  # limit of each coordinate and size, in board units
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
    "frame": "frame",
    "image": "image",
    "markdown": "file-text",
    "file": "file",
    "embed": "app-window",
    "layers": "layers",
    "lock": "lock",
    "unlock": "lock-open",
    "hide": "eye-off",
    "show": "eye",
    "front": "arrow-up-to-line",
    "back": "arrow-down-to-line",
    "forward": "chevron-up",
    "backward": "chevron-down",
    "group": "group",
    "ungroup": "ungroup",
}


def _number(value: Any, name: str) -> int | float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    if abs(value) > MAX_COORD:  # before isfinite: `math.isfinite(10**400)` overflows
        raise ValueError(f"{name} outside the limit of ±{MAX_COORD}")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return value


def _text(value: Any, name: str, limit: int) -> None:
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError(f"{name} must be a text of up to {limit} characters, got {value!r:.40}")


@dataclass(frozen=True, slots=True)
class Shape:
    """A `Whiteboard` shape. `id` is unique on the board; `type` is one of `SHAPE_TYPES`.

    `x`, `y` is the top-left corner (for `line` and `arrow`, the start; `w`, `h` reaches the end and can be
    negative). `points` only exists on the freehand stroke (`pen`) and is relative to `x`, `y`. `color` is a theme token
    (`COLORS`); `fill` fills rectangle, ellipse and diamond. `text` shows inside the shape (never HTML): it is the
    title of a `frame`, the Markdown source of a `markdown` and the name of a `file`.

    `src` is the picture of an `image` (checked like `Image`). `start` and `end` (line and arrow) are the ids of the
    shapes the ends are attached to, "" when free; an id that does not exist is cleared. `group` ties shapes that
    select, move and delete together. `embed` (an `embed` shape) is the `key` of the `Whiteboard` child drawn
    inside the box. `locked` shapes cannot be moved, edited or erased; `hidden` ones are not drawn.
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
    src: str = ""
    start: str = ""
    end: str = ""
    group: str = ""
    embed: str = ""
    locked: bool = False
    hidden: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not 0 < len(self.id) <= MAX_ID:
            raise ValueError(f"shape id must be a text of 1 to {MAX_ID} characters")
        if self.type not in SHAPE_TYPES:
            raise ValueError(f"unknown type {self.type!r}; use {', '.join(SHAPE_TYPES)}")
        if self.color not in COLORS:
            raise ValueError(f"unknown color {self.color!r}; use {', '.join(COLORS)}")
        if not isinstance(self.text, str) or len(self.text) > MAX_TEXT:
            raise ValueError(f"text must have at most {MAX_TEXT} characters")
        for name in ("fill", "locked", "hidden"):
            if not isinstance(getattr(self, name), bool):
                raise ValueError(f"{name} must be true or false, got {getattr(self, name)!r:.40}")
        for name in ("x", "y", "w", "h"):
            _number(getattr(self, name), name)
        self._check_points()
        self._check_links()

    def _check_points(self) -> None:
        if not isinstance(self.points, (list, tuple)) or len(self.points) > MAX_POINTS:
            raise ValueError(f"points must be a list of up to {MAX_POINTS} points")
        if self.points and self.type != "pen":
            raise ValueError("only the freehand stroke (pen) has points")
        pairs = []
        for point in self.points:
            if not isinstance(point, (list, tuple)) or len(point) != 2:
                raise ValueError("each point is an (x, y) pair")
            pairs.append((_number(point[0], "point x"), _number(point[1], "point y")))
        object.__setattr__(self, "points", tuple(pairs))

    def _check_links(self) -> None:
        for name in ("start", "end", "group", "src", "embed"):
            _text(getattr(self, name), name, {"src": MAX_HELD_SRC, "embed": MAX_EMBED}.get(name, MAX_ID))
        if (self.start or self.end) and self.type not in LINEAR:
            raise ValueError(f"start and end only belong to a line or an arrow, got a {self.type!r}")
        if self.embed and (self.type != "embed" or not self.embed.isprintable()):
            raise ValueError(f"embed must be plain text on an embed shape, got {self.embed!r:.40} on a {self.type!r}")
        if self.src and self.type != "image":
            raise ValueError(f"src only belongs to an image, got a {self.type!r}")
        if self.src:
            try:
                _image_src(self.src, "src")
            except ValueError:
                raise ValueError(
                    f"src must be a data:image URL, an outbound http(s) URL or a media_url(), got {self.src!r:.60}"
                ) from None

    def to_json(self) -> dict[str, Any]:
        return {f.name: getattr(self, f.name) for f in fields(self)} | {"points": [list(p) for p in self.points]}


FIELDS = frozenset(f.name for f in fields(Shape))


def _unlink(items: tuple[Shape, ...]) -> tuple[Shape, ...]:
    """The shapes with the connector ends that point at nothing (a missing shape, a line) set free."""
    targets = {s.id for s in items if s.type not in UNANCHORED}
    out = []
    for s in items:
        start, end = (s.start if s.start in targets else ""), (s.end if s.end in targets else "")
        out.append(s if (start, end) == (s.start, s.end) else replace(s, start=start, end=end))
    return tuple(out)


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
    if sum(len(s.src) for s in items) > MAX_TOTAL_SRC:
        raise ValueError(f"the board accepts up to {MAX_TOTAL_SRC} characters of image data in total")
    return _unlink(items)


def _merge(items: tuple[Shape, ...], data: Any, dropped: Collection[str] = ()) -> list[Shape]:
    """The list the page means. `data` is `{"order": [id, ...], "shapes": [...]}`: the ids of the new list in order,
    and a dict for each shape that is new (all fields) or changed (`id` plus the fields that changed). Every id of
    `order` must be a shape the board holds or one of `shapes`; the page cannot name what neither side has.

    With `gone` (the ids the page removed) the page may have made the change before it saw this board: `_late`.
    `dropped` are the new shapes of the page that the app got and did not keep: told `again`, they stay out."""
    order, delta, gone, again = _envelope(data)
    now = {s.id: s for s in items}
    if gone is not None:
        order, delta = _late(items, order, delta, gone, set(again) & set(dropped))
    sent = _sent(now, delta)
    if not all(isinstance(i, str) for i in order) or len(set(order)) != len(order):
        raise ValueError("`order` must list each shape id once")
    if unknown := [i for i in order if i not in now and i not in sent] or [i for i in sent if i not in order]:
        raise ValueError(f"shape id {unknown[0]!r:.40} is not on the board or not in `order`")
    return [sent[i] if i in sent else now[i] for i in order]


def _envelope(data: Any) -> tuple[Any, list[Any], list[Any] | None, list[Any]]:
    """`order`, `shapes`, `gone` and `again` of a change, with their shape and size checked."""
    if not isinstance(data, dict) or set(data) - {"gone", "again"} != {"order", "shapes"}:
        raise ValueError("invalid change")
    order, delta, gone, again = data["order"], data["shapes"], data.get("gone"), data.get("again", [])
    lists = [part for part in (order, delta, gone) if part is not None] + [again]
    if delta is None or (order is None and gone is None) or any(not isinstance(p, list) for p in lists):
        raise ValueError("invalid change")
    if max(len(part) for part in lists) > MAX_SHAPES or not all(isinstance(i, str) for i in (*(gone or ()), *again)):
        raise ValueError("invalid change")
    return order, delta, gone, again


def _late(
    items: tuple[Shape, ...], order: Any, delta: list[Any], gone: list[str], dropped: set[str]
) -> tuple[list[str], list[Any]]:
    """A change in the terms of the board the app has now: what the app removed stays out (a patch of it has only some
    of the fields) and what it added stays in. `order` None keeps the order. The page does the same (wire.js)."""
    held = {s.id for s in items}
    kept = []
    for raw in delta:
        if not isinstance(raw, dict) or not isinstance(raw.get("id"), str):
            raise ValueError("invalid shape")
        if raw["id"] in held or (order is not None and set(raw) == FIELDS and raw["id"] not in dropped):
            kept.append(raw)
    if order is None:
        return [s.id for s in items], kept
    return late_order(items, order, {raw["id"] for raw in kept}, gone), kept


def _sent(now: dict[str, Shape], delta: list[Any]) -> dict[str, Shape]:
    """The new and changed shapes of a change, by id, each one validated."""
    sent: dict[str, Shape] = {}
    points = 0
    for raw in delta:
        if not isinstance(raw, dict) or not set(raw) <= FIELDS or not isinstance(raw.get("id"), str):
            raise ValueError("invalid shape")
        if raw["id"] in sent:
            raise ValueError("shape `id`s must be unique")
        if isinstance(raw.get("src"), str) and len(raw["src"]) > MAX_SRC:
            raise ValueError("image too large")  # the page's own cap; a larger one the app holds is never resent
        try:
            sent[raw["id"]] = Shape(**((now[raw["id"]].to_json() if raw["id"] in now else {}) | raw))
        except TypeError as exc:  # missing field (`type` of a new shape)
            raise ValueError("invalid shape") from exc
        points += len(sent[raw["id"]].points)
        if points > MAX_TOTAL_POINTS:  # refuse early, without validating the rest
            raise ValueError(f"the board accepts up to {MAX_TOTAL_POINTS} stroke points in total")
    return sent


def _page_cleaner(items: tuple[Shape, ...]) -> Callable[..., tuple[Shape, ...]]:
    """Validates what the page sends on `change`. A local picture (`file:` or a path) is only accepted when the
    board already holds that same `src`: the page can keep what the app put there, never name a new file."""
    known = {s.src for s in items if s.src}

    def clean(data: Any, dropped: Collection[str] = ()) -> tuple[Shape, ...]:
        shapes = _check_all(_merge(items, data, dropped))
        for s in shapes:
            if s.src and s.src not in known and not s.src.strip().lower().startswith(REMOTE_SRC):
                raise ValueError(f"src {s.src!r:.60} is a local file the board does not hold; only the app can add one")
        return shapes

    return clean


def _file_opener(items: tuple[Shape, ...]) -> Callable[[Any], Shape]:
    """Validates what the page sends on `open`: the id of a `file` shape that is on the board now."""
    files = {s.id: s for s in items if s.type == "file"}

    def clean(data: Any) -> Shape:
        if not isinstance(data, str) or data not in files:
            raise ValueError(f"open must be the id of a file shape, got {data!r:.40}")
        return files[data]

    return clean


class Whiteboard(Node):
    """Infinite whiteboard: toolbar, colors, pan and zoom, selection, undo, text editing, connectors, groups, layers.

    `Whiteboard(Board.shapes)` binds the `Shape` tuple to a state field and writes on its own; `Whiteboard(shapes,
    on_change=Board.draw)` calls `draw(state, shapes)` instead. On pointer release the page sends only what changed;
    the handler gets the whole list, already validated (`ValueError` rejects the change). A change travels in one
    web request of at most `MAX_BODY` bytes, so one image holds up to `MAX_IMAGE_BYTES` (about 640 KB). `tool` is the
    starting tool (`TOOLS`); `readonly=True` only allows pan and zoom; `grid=False` removes the dot grid; `height` is
    the board height.

    The children are components drawn inside the `embed` shapes: the child whose `key` is `Shape.embed` fills the
    box and stays interactive. `on_open(state, shape)` runs when a `file` card is double-clicked (the page has no
    file access: opening is the app's job). A `markdown` shape is rendered here, with `render_markdown`.

    `on_select(state, ids)` gets the ids of the selected shapes in the order of the board, when a click or a drag ends.
    `on_view(state, view)` gets a `BoardView(x, y, zoom)` when a pan or a zoom ends, and `view` is the one the board
    starts with. `on_edit(state, editing)` gets `True` when the user opens a text or presses the pointer on the board
    and `False` when it ends, after `on_change`; a pan is no edit. `whiteboard_goto(key, id)` selects a shape and
    centers the board on it.

    Shortcuts: V select, H hand, R, O, D, L, A, P, T, N, F frame, M markdown, E eraser; Delete erases, Ctrl+D
    duplicates, Ctrl+A all, Ctrl+G groups, Ctrl+Shift+G ungroups, ] and [ move a layer, Ctrl+] and Ctrl+[ go to the
    front or the back, arrows move, Ctrl+Z undoes, Ctrl+Shift+Z or Ctrl+Y redoes, Esc goes back to select.
    """

    kind = "whiteboard"

    def __init__(
        self,
        shapes: Any = (),
        *children: Any,
        on_change: Handler | None = None,
        on_open: Handler | None = None,
        on_select: Handler | None = None,
        on_view: Handler | None = None,
        on_edit: Handler | None = None,
        view: BoardView | None = None,
        tool: Tool = "select",
        readonly: bool = False,
        grid: bool = True,
        height: int | str = "30rem",
        label: str | None = None,
        value: Any = UNSET,
        **props: Any,
    ) -> None:
        if tool not in TOOLS:
            raise ValueError(f"unknown tool {tool!r}; use {', '.join(TOOLS)}")
        current, setter = bind(shapes, kind="Whiteboard")
        items = _check_all(current or ())
        super().__init__(
            *children,
            shapes=[s.to_json() for s in items],
            html={s.id: render_markdown(s.text) for s in items if s.type == "markdown"} or None,
            view=None if view is None else list(check_view(view)),
            tool=tool,
            readonly=True if readonly else None,
            grid=grid,
            height=height,
            label=pick(label, "whiteboard.label"),
            icons={name: icon_svg(icon) for name, icon in ICONS.items()},
            limits={"body": MAX_BODY, "image": MAX_IMAGE_BYTES, "src": MAX_SRC, "total": MAX_TOTAL_SRC},
            **props,
        )
        if any(c.key is None for c in self.children):
            raise ValueError("Whiteboard children need a `key`, the one an `embed` shape names")
        self._took: str | None = None  # the last change of the page that arrived
        self._added: set[str] = set()  # ids the page added since the app last changed the board
        # those the app did not keep, while the page may tell them again
        # shortcut: one the user brings back in a send that fails is left out of the next change too, name the change
        # each came in when a transport starts losing sends
        self._dropped: set[str] = set()
        merged = _page_cleaner(items)
        held = {s.id for s in items}

        def clean(data: Any) -> tuple[Shape, ...]:
            data = self._take(data)
            shapes = merged(data, self._dropped)
            if not data.get("again"):
                self._dropped = set()
            self._added = {s.id for s in shapes} - held
            return shapes

        self.on("change", on_change or _clean_handler(clean, setter), value, clean=clean if on_change else None)
        self.on("open", on_open, clean=_file_opener(items))
        self.on("select", on_select, clean=selection_cleaner([s.id for s in items]))
        self.on("view", on_view, clean=check_view)
        self.on("edit", on_edit, clean=clean_edit)

    def follow(self, old: Node) -> None:
        if isinstance(old, Whiteboard):
            self._took = old._took
            # Only a new board says which change it already counts (before it), so the page puts the later ones over it.
            new = self.props["shapes"] != old.props["shapes"]
            took = self._took if new else old.props.get("took")
            added = old._added - {s["id"] for s in self.props["shapes"]}
            self._added = set() if new else old._added
            self._dropped = old._dropped | added if new else old._dropped
            if took is not None:
                self.props = {"took": took, **self.props}

    def _take(self, data: Any) -> Any:
        """Notes which change of the page this is (`n`), refused or not, and gives the change without it."""
        if not isinstance(data, dict) or "n" not in data:
            return data
        if isinstance(n := data["n"], str) and len(n) <= MAX_ID:
            self._took = n
        return {k: v for k, v in data.items() if k != "n"}
