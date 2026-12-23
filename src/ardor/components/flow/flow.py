"""FlowEditor: node flow editor with nodes linked by wires (visual automation).

The nodes and wires live in the app state. Each page change (move, link, delete, undo) reaches
Python as an already validated `FlowChange`, with the same rule as the JS (no node linked to itself, no duplicate, no
cycle); the handler writes `change.nodes` and `change.edges`. The JS only draws and navigates.
"""

from __future__ import annotations

import dataclasses
import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from ...icons import icon_svg
from ...tree import Node

type Handler = Callable[..., Any]
type FlowKind = Literal["trigger", "action", "condition", "output"]
type FlowStatus = Literal["running", "success", "error"]

FLOW_KINDS = ("trigger", "action", "condition", "output")
FLOW_STATUS = ("running", "success", "error")
KIND_ICONS = {"trigger": "zap", "action": "settings", "condition": "git-branch", "output": "flag"}
MAX_NODES = 500
MAX_EDGES = 2000
MAX_ID = 64  # characters of an id (node, wire or port)
MAX_TEXT = 200  # characters of a title, description or label
MAX_PORTS = 8
MAX_PALETTE = 32  # templates in the "Add" menu
MAX_COORD = 100_000  # world px, both ways
LAYER_GAP = (280, 140)  # px between columns and between rows of `auto_layout`


def _text(value: Any, what: str, limit: int, *, empty: bool = False) -> str:
    if not isinstance(value, str) or len(value) > limit or not (value or empty):
        raise ValueError(f"invalid {what}: use a text of {'0' if empty else '1'} to {limit} characters")
    return value


def _coord(value: Any, what: str) -> float:
    try:
        finite = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    except OverflowError:  # int too large for float
        finite = False
    if not finite:
        raise ValueError(f"{what} must be a finite number")
    if abs(value) > MAX_COORD:
        raise ValueError(f"{what} outside -{MAX_COORD}..{MAX_COORD}")
    return value


def _ports(value: Any, what: str) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)) or len(value) > MAX_PORTS:
        raise ValueError(f"{what}: a list of up to {MAX_PORTS} ports")
    for port in value:
        _text(port, "port name", MAX_ID)
    if len(set(value)) != len(value):
        raise ValueError(f"{what}: duplicate ports")
    return tuple(value)


@dataclass(frozen=True, slots=True)
class FlowNode:
    """`FlowEditor` node. `id` is unique; `x` and `y` are the position in the world (px).

    `kind` (`trigger`, `action`, `condition`, `output`) gives the accent color; `icon` is a Lucide name (the
    default comes from `kind`). `inputs` and `outputs` name the ports (up to 8 each). `status` (`running`,
    `success`, `error` or `None`) sets the ring and the state icon.
    """

    id: str
    title: str
    x: float
    y: float
    kind: FlowKind = "action"
    icon: str | None = None
    description: str = ""
    inputs: tuple[str, ...] = ("in",)
    outputs: tuple[str, ...] = ("out",)
    status: FlowStatus | None = None

    def __post_init__(self) -> None:
        _text(self.id, "node id", MAX_ID)
        _text(self.title, "node title", MAX_TEXT)
        _text(self.description, "node description", MAX_TEXT, empty=True)
        _coord(self.x, "x")
        _coord(self.y, "y")
        if self.kind not in FLOW_KINDS:
            raise ValueError(f"unknown kind {self.kind!r}; use {', '.join(FLOW_KINDS)}")
        if self.status is not None and self.status not in FLOW_STATUS:
            raise ValueError(f"unknown status {self.status!r}; use {', '.join(FLOW_STATUS)} or None")
        object.__setattr__(self, "inputs", _ports(self.inputs, "inputs"))
        object.__setattr__(self, "outputs", _ports(self.outputs, "outputs"))
        icon_svg(self.icon or KIND_ICONS[self.kind])  # an unknown name raises KeyError with suggestions

    def to_json(self) -> dict[str, Any]:
        name = self.icon or KIND_ICONS[self.kind]
        out: dict[str, Any] = {
            "id": self.id,
            "title": self.title,
            "x": self.x,
            "y": self.y,
            "kind": self.kind,
            "icon": icon_svg(name),
            "icon_name": name,
            "description": self.description,
            "inputs": list(self.inputs),
            "outputs": list(self.outputs),
        }
        if self.status:
            out["status"] = self.status
        return out


@dataclass(frozen=True, slots=True)
class FlowEdge:
    """`FlowEditor` wire: from port `source_port` of node `source` to port `target_port` of node `target`."""

    id: str
    source: str
    target: str
    source_port: str = "out"
    target_port: str = "in"
    label: str = ""

    def __post_init__(self) -> None:
        for what, value in (("id", self.id), ("source", self.source), ("target", self.target)):
            _text(value, f"wire {what}", MAX_ID)
        _text(self.source_port, "porta", MAX_ID)
        _text(self.target_port, "porta", MAX_ID)
        _text(self.label, "wire label", MAX_TEXT, empty=True)

    def to_json(self) -> dict[str, str]:
        return dataclasses.asdict(self)


@dataclass(frozen=True, slots=True)
class FlowChange:
    """What `on_change` receives: all nodes and wires as they ended up on the page, already validated."""

    nodes: tuple[FlowNode, ...]
    edges: tuple[FlowEdge, ...]


def link_error(nodes: dict[str, FlowNode], edges: Iterable[FlowEdge], new: FlowEdge) -> str | None:
    """Why `new` cannot enter `edges` (or `None` if it can). The same rule runs in the JS."""
    source, target = nodes.get(new.source), nodes.get(new.target)
    if source is None or target is None:
        return "the wire links a node that does not exist"
    if new.source_port not in source.outputs or new.target_port not in target.inputs:
        return "porta inexistente"
    if new.source == new.target:
        return "a node cannot link to itself"
    key = (new.source, new.source_port, new.target, new.target_port)
    follow: dict[str, list[str]] = {}
    for e in edges:
        if (e.source, e.source_port, e.target, e.target_port) == key:
            return "that link already exists"
        follow.setdefault(e.source, []).append(e.target)
    seen, todo = set(), [new.target]
    while todo:  # does the target already reach the source? then it would close a cycle
        here = todo.pop()
        if here == new.source:
            return "that link would close a cycle"
        if here not in seen:
            seen.add(here)
            todo.extend(follow.get(here, ()))
    return None


def _check_flow(nodes: Sequence[FlowNode], edges: Sequence[FlowEdge]) -> dict[str, FlowNode]:
    if len(nodes) > MAX_NODES or len(edges) > MAX_EDGES:
        raise ValueError(f"the flow takes at most {MAX_NODES} nodes and {MAX_EDGES} wires")
    by_id = {n.id: n for n in nodes}
    if len(by_id) != len(nodes) or len({e.id for e in edges}) != len(edges):
        raise ValueError("node and wire ids must be unique")
    kept: list[FlowEdge] = []
    for edge in edges:
        if (why := link_error(by_id, kept, edge)) is not None:
            raise ValueError(f"wire {edge.id!r}: {why}")
        kept.append(edge)
    return by_id


def auto_layout(nodes: Iterable[FlowNode], edges: Iterable[FlowEdge]) -> tuple[FlowNode, ...]:
    """The nodes in layers from left to right (topological order); each node sits one layer after the
    deepest of its predecessors. Does not touch the originals."""
    items, links = tuple(nodes), tuple(edges)
    by_id = _check_flow(items, links)
    layer = dict.fromkeys(by_id, 0)
    for _ in by_id:  # relax the edges; without a cycle, it stops after at most len(nodes) passes
        moved = False
        for e in links:
            if layer[e.target] < layer[e.source] + 1:
                layer[e.target] = layer[e.source] + 1
                moved = True
        if not moved:
            break
    rows: dict[int, int] = {}
    out = []
    for n in items:
        row = rows[layer[n.id]] = rows.get(layer[n.id], -1) + 1
        out.append(dataclasses.replace(n, x=layer[n.id] * LAYER_GAP[0], y=row * LAYER_GAP[1]))
    return tuple(out)


def _clean_ref(item: Any, known: dict[str, FlowNode]) -> FlowNode:
    """`[id, x, y]` of a node Python knows, or `[id, x, y, data]` of one the page restored."""
    if not isinstance(item, (list, tuple)) or len(item) not in (3, 4) or not isinstance(item[0], str):
        raise ValueError("invalid node")
    nid, x, y, *rest = item
    x, y = _coord(x, "x"), _coord(y, "y")
    if nid in known:
        node = dataclasses.replace(known[nid], x=x, y=y)
        if not rest:
            return node
        if not isinstance(rest[0], dict) or rest[0].keys() != {"title"}:  # rename: the only field the page changes
            raise ValueError("invalid node")
        return dataclasses.replace(node, title=rest[0]["title"])
    keys = {"title", "kind", "icon_name", "description", "inputs", "outputs"}
    if not rest or not isinstance(rest[0], dict) or not rest[0].keys() <= keys:
        raise ValueError("unknown node")
    fields: dict[str, Any] = {("icon" if k == "icon_name" else k): v for k, v in rest[0].items()}
    try:
        return FlowNode(nid, fields.pop("title", ""), x, y, **fields)
    except (KeyError, TypeError) as exc:  # nonexistent icon, wrong type: everything becomes ValueError
        raise ValueError(f"invalid node: {exc}") from None


def _palette_item(item: Any) -> dict[str, Any]:
    """A template in the "Add" menu: a `FlowNode` (id, x and y do not count) or `(kind, title, icon)`."""
    if isinstance(item, FlowNode):
        node = item
    elif isinstance(item, tuple) and len(item) == 3:
        kind, title, icon = item
        inputs = () if kind == "trigger" else ("in",)
        outputs = () if kind == "output" else ("out",)
        node = FlowNode("modelo", title, 0, 0, kind, icon, inputs=inputs, outputs=outputs)
    else:
        raise ValueError("palette: use `FlowNode` or `(kind, title, icon)`")
    return {k: v for k, v in node.to_json().items() if k not in ("id", "x", "y", "status")}


def _clean_change(data: Any, known: dict[str, FlowNode], old: dict[str, FlowEdge]) -> FlowChange:
    if not isinstance(data, dict) or data.keys() != {"nodes", "edges"}:
        raise ValueError("invalid flow change")
    raw_nodes, raw_edges = data["nodes"], data["edges"]
    if not isinstance(raw_nodes, list) or not isinstance(raw_edges, list):
        raise ValueError("invalid flow change")
    nodes = tuple(_clean_ref(item, known) for item in raw_nodes)
    by_id = _check_flow(nodes, ())
    edges: list[FlowEdge] = []
    for item in raw_edges:
        if not isinstance(item, (list, tuple)) or len(item) != 6:
            raise ValueError("invalid wire")
        edge = FlowEdge(*item)
        if edge.id in old and dataclasses.replace(old[edge.id], label=edge.label) != edge:
            raise ValueError("the page does not swap the ends of an existing wire")
        if (why := link_error(by_id, edges, edge)) is not None:
            raise ValueError(why)
        edges.append(edge)
    if len(edges) > MAX_EDGES or len({e.id for e in edges}) != len(edges):
        raise ValueError("duplicate wire ids or too many wires")
    return FlowChange(nodes, tuple(edges))


class FlowEditor(Node):
    """Flow editor: nodes as cards linked by curved wires, with pan, zoom, minimap and undo.

    `FlowEditor(s.nodes, s.edges, on_change=Flow.change, on_select=Flow.select, on_run=Flow.run)`

    `on_change(state, change)` receives a `FlowChange` (`nodes`, `edges`) already validated; the handler writes both
    fields. `on_select(state, id)` receives the node id when only one is selected (or `None`). `on_run(state, id)`
    binds the ▶ button of each node. `palette` (tuple of template `FlowNode`, or of `(kind, title, icon)`) adds the
    "Add" menu (and the double click on the background): the new node is born with an id generated by the page and
    reaches `on_change` already validated. Double click on a node title or on a wire renames the node or edits the
    label. If the handler refuses (`ValueError`) or does not write, the page snaps back in ~600 ms to what Python
    has. With `readonly=True` or without `on_change` nothing is edited (pan, zoom and selection stay).
    Dragging the header moves the node; pulling from an output port to an input port links (refuses itself,
    duplicate and cycle); Delete erases the selection; Shift or the rectangle selects several; Ctrl+wheel zooms; Ctrl+Z
    undoes. Keyboard: Tab walks the nodes, arrows move, Enter selects, `C` links (Tab picks the target).
    """

    kind = "flow"

    def __init__(
        self,
        nodes: Iterable[FlowNode],
        edges: Iterable[FlowEdge] = (),
        *,
        on_change: Handler | None = None,
        on_select: Handler | None = None,
        on_run: Handler | None = None,
        palette: Sequence[FlowNode | tuple[str, str, str]] = (),
        readonly: bool = False,
        height: int | str = 120,
        label: str | None = None,
        **props: Any,
    ) -> None:
        items, links = tuple(nodes), tuple(edges)
        known = _check_flow(items, links)
        old = {e.id: e for e in links}
        models = [_palette_item(item) for item in palette]
        if len(models) > MAX_PALETTE:
            raise ValueError(f"the palette takes at most {MAX_PALETTE} templates")
        icons = {name: icon_svg(name) for name in ("play", "plus", "minus", "maximize", "loader-circle")}
        super().__init__(
            nodes=[n.to_json() for n in items],
            edges=[e.to_json() for e in links],
            editable=True if on_change and not readonly else None,
            runnable=True if on_run else None,
            palette=models or None,
            icons=icons,
            label=label,
            height=height,
            **props,
        )
        self.on("change", on_change, clean=lambda d: _clean_change(d, known, old))
        self.on("select", on_select, clean=lambda d: _clean_select(d, known))
        self.on("run", on_run, clean=lambda d: _clean_select(d, known, required=True))


def _clean_select(data: Any, known: dict[str, FlowNode], *, required: bool = False) -> str | None:
    if data is None and not required:
        return None
    if not isinstance(data, str) or data not in known:
        raise ValueError("unknown node")
    return data
