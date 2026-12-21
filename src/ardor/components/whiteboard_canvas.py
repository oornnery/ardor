"""JSON Canvas 1.0 (https://jsoncanvas.org/spec/1.0/) import and export for `Whiteboard` shapes.

Export: rect, ellipse, diamond, text, note and markdown become text nodes; frame becomes a group node; file
becomes a file node; image with an http(s) `src` becomes a link node. A line or arrow attached at both ends
(`start` and `end`) becomes an edge. `canvas_losses` lists what a file cannot hold: freehand strokes, free
lines, embeds, data-URL images, hidden shapes and edges to shapes that were dropped.

Import: text node becomes markdown, group becomes frame, file becomes file (path as text), link becomes file
(URL as text, never followed). Edges become arrows (or lines when `toEnd` is "none") attached to both nodes.
Unknown node types and edges to missing nodes are skipped; any malformed value raises `ValueError`.
"""

from __future__ import annotations

import dataclasses
import re
from typing import Any

from .whiteboard import MAX_ID, MAX_SHAPES, MAX_TEXT, Shape, _number
from .whiteboard_svg import field, visible

TEXT_TYPES = ("rect", "ellipse", "diamond", "text", "note", "markdown")
TO_CANVAS = {"destructive": "1", "warning": "2", "success": "4", "info": "5", "primary": "6"}
FROM_CANVAS = {"1": "destructive", "2": "warning", "3": "warning", "4": "success", "5": "info", "6": "primary"}
SIDES = ("top", "right", "bottom", "left")
ENDS = ("none", "arrow")
HEX_COLOR = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
LINK = re.compile(r"^https?://", re.I)


def _is_edge(s: Any, ids: set[str]) -> bool:
    return s.type in ("line", "arrow") and field(s, "start") in ids and field(s, "end") in ids and s.start != s.end


def _node_kind(s: Any) -> str | None:
    """The JSON Canvas node type a shape becomes, or None when it cannot be a node."""
    if s.type in TEXT_TYPES:
        return "text"
    if s.type == "frame":
        return "group"
    if s.type == "file":
        return "file"
    if s.type == "image" and LINK.match(field(s, "src")):
        return "link"
    return None


def _split(shapes: Any) -> tuple[list[Any], list[Any], list[Any]]:
    """Shapes that become nodes, edges, and what is lost (in board order)."""
    items = list(shapes)
    shown = visible(items)
    nodes = [s for s in shown if _node_kind(s)]
    ids = {s.id for s in nodes}
    edges = [s for s in shown if _is_edge(s, ids)]
    kept = {s.id for s in nodes + edges}
    return nodes, edges, [s for s in items if s.id not in kept]


def canvas_losses(shapes: Any) -> tuple[Shape, ...]:
    """The shapes `shapes_to_canvas` leaves out, so an app can warn before the user saves."""
    return tuple(_split(shapes)[2])


def _node(s: Any) -> dict[str, Any]:
    kind = _node_kind(s)
    x, y, w, h = _rect(s)
    out: dict[str, Any] = {"id": s.id, "type": kind, "x": x, "y": y, "width": w, "height": h}
    if kind == "text":
        out["text"] = s.text
    elif kind == "group":
        out["label"] = s.text
    elif kind == "file":
        out["file"] = s.text
    else:
        out["url"] = s.src
    if s.color in TO_CANVAS:
        out["color"] = TO_CANVAS[s.color]
    return out


def _rect(s: Any) -> tuple[int, int, int, int]:
    x, y = min(s.x, s.x + s.w), min(s.y, s.y + s.h)
    return round(x), round(y), max(1, round(abs(s.w))), max(1, round(abs(s.h)))


def _edge(s: Any) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": s.id,
        "fromNode": s.start,
        "toNode": s.end,
        "fromEnd": "none",
        "toEnd": "arrow" if s.type == "arrow" else "none",
    }
    if s.text:
        out["label"] = s.text
    if s.color in TO_CANVAS:
        out["color"] = TO_CANVAS[s.color]
    return out


def shapes_to_canvas(shapes: Any) -> dict[str, Any]:
    """A JSON Canvas document (`{"nodes": [...], "edges": [...]}`); see `canvas_losses` for what it leaves out."""
    nodes, edges, _ = _split(shapes)
    return {"nodes": [_node(s) for s in nodes], "edges": [_edge(s) for s in edges]}


def _make(**values: Any) -> Shape:
    """A `Shape` with the fields this version of the class has (older ones lack `group`, `src`...)."""
    known = {f.name for f in dataclasses.fields(Shape)}
    return Shape(**{k: v for k, v in values.items() if k in known})


def _text(raw: dict[str, Any], key: str, *, required: bool = False) -> str:
    value = raw.get(key, "" if not required else None)
    if not isinstance(value, str) or len(value) > MAX_TEXT:
        raise ValueError(f"{key} must be a text of up to {MAX_TEXT} characters")
    return value


def _color(raw: dict[str, Any]) -> str:
    value = raw.get("color")
    if value is None:
        return "default"
    if not isinstance(value, str) or not (value in FROM_CANVAS or HEX_COLOR.match(value)):
        raise ValueError('color must be "1" to "6" or a hex color')
    return FROM_CANVAS.get(value, "default")


def _unique(raw_id: Any, taken: set[str]) -> str:
    if not isinstance(raw_id, str) or not raw_id or len(raw_id) > 10 * MAX_ID:
        raise ValueError(f"id must be a text of 1 to {10 * MAX_ID} characters")
    base = raw_id[:MAX_ID]
    name, n = base, 1
    while name in taken:
        n += 1
        suffix = f"-{n}"
        name = base[: MAX_ID - len(suffix)] + suffix
    taken.add(name)
    return name


def _listing(data: dict[str, Any], key: str) -> list[dict[str, Any]]:
    items = data.get(key, [])
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        raise ValueError(f"{key} must be a list of objects")
    return items


def _import_node(raw: dict[str, Any], sid: str) -> Shape | None:
    kind = raw.get("type")
    if not isinstance(kind, str):
        raise ValueError("node type must be a text")
    geometry = {n: _number(raw.get(k), k) for n, k in (("x", "x"), ("y", "y"), ("w", "width"), ("h", "height"))}
    if geometry["w"] < 0 or geometry["h"] < 0:
        raise ValueError("width and height must not be negative")
    base = {"id": sid, "color": _color(raw), **geometry}
    if kind == "text":
        return _make(type="markdown", text=_text(raw, "text"), **base)
    if kind == "group":
        return _make(type="frame", text=_text(raw, "label"), **base)
    if kind == "file":
        return _make(type="file", text=_text(raw, "file", required=True), **base)
    if kind == "link":
        return _make(type="file", text=_text(raw, "url", required=True), **base)
    return None  # unknown node types are skipped


def _import_edge(raw: dict[str, Any], sid: str, nodes: dict[str, Shape]) -> Shape | None:
    ends = {}
    for key in ("fromEnd", "toEnd"):
        ends[key] = raw.get(key, "none" if key == "fromEnd" else "arrow")
        if ends[key] not in ENDS:
            raise ValueError(f"{key} must be one of {', '.join(ENDS)}")
    for key in ("fromSide", "toSide"):
        if raw.get(key) is not None and raw[key] not in SIDES:
            raise ValueError(f"{key} must be one of {', '.join(SIDES)}")
    refs = [raw.get("fromNode"), raw.get("toNode")]
    if not all(isinstance(r, str) for r in refs):
        raise ValueError("fromNode and toNode must be texts")
    a, b = (nodes.get(r) for r in refs)
    text, color = _text(raw, "label"), _color(raw)  # validated even when the edge is skipped
    if a is None or b is None:
        return None
    ax, ay = a.x + a.w / 2, a.y + a.h / 2
    bx, by = b.x + b.w / 2, b.y + b.h / 2
    return _make(
        id=sid, type="line" if ends["toEnd"] == "none" else "arrow", x=ax, y=ay, w=bx - ax, h=by - ay,
        text=text, color=color, start=a.id, end=b.id,
    )  # fmt: skip


def canvas_to_shapes(data: Any) -> tuple[Shape, ...]:
    """Shapes from a JSON Canvas document. Untrusted input: anything malformed raises `ValueError`."""
    if not isinstance(data, dict):
        raise ValueError("a JSON Canvas is an object with `nodes` and `edges`")
    raw_nodes, raw_edges = _listing(data, "nodes"), _listing(data, "edges")
    if len(raw_nodes) + len(raw_edges) > MAX_SHAPES:
        raise ValueError(f"the board accepts up to {MAX_SHAPES} shapes")
    taken: set[str] = set()
    nodes: dict[str, Shape] = {}
    shapes: list[Shape] = []
    for raw in raw_nodes:
        shape = _import_node(raw, _unique(raw.get("id"), taken))
        if shape is not None:
            shapes.append(shape)
            nodes.setdefault(raw["id"], shape)  # edges point at the first node with that id
    for raw in raw_edges:
        edge = _import_edge(raw, _unique(raw.get("id"), taken), nodes)
        if edge is not None:
            shapes.append(edge)
    return tuple(shapes)
