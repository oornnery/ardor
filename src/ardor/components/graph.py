"""Graph: interactive graph of linked notes, with force simulation and canvas (like a notes app graph view).

The data arrives validated in Python (unique ids, edges between ids that exist, limits); the simulation and
drawing stay in the JS. Picking a node calls `on_select(state, id)`.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from ..tree import Node

type Handler = Callable[..., Any]

MAX_NODES = 5000
MAX_EDGES = 20_000
MAX_ID = 64  # characters of an id or a group
MAX_LABEL = 200
MIN_SIZE, MAX_SIZE = 0.25, 8.0


@dataclass(frozen=True, slots=True)
class GraphNode:
    """`Graph` node: unique `id`, `label` (the visible text), `group` (decides the color) and `size` (1 = normal)."""

    id: str
    label: str
    group: str = ""
    size: float = 1.0

    def __post_init__(self) -> None:
        for what, value, limit in (("id", self.id, MAX_ID), ("label", self.label, MAX_LABEL)):
            if not isinstance(value, str) or not 0 < len(value) <= limit:
                raise ValueError(f"invalid node {what}: use a text of 1 to {limit} characters")
        if not isinstance(self.group, str) or len(self.group) > MAX_ID:
            raise ValueError(f"invalid group: use a text of up to {MAX_ID} characters")
        size = self.size
        if isinstance(size, bool) or not isinstance(size, (int, float)) or not math.isfinite(size):
            raise ValueError("size must be a finite number")
        if not MIN_SIZE <= size <= MAX_SIZE:
            raise ValueError(f"size outside {MIN_SIZE}..{MAX_SIZE}")


def _check_graph(nodes: tuple[GraphNode, ...], edges: tuple[Any, ...]) -> tuple[dict[str, int], list[list[int]]]:
    if len(nodes) > MAX_NODES or len(edges) > MAX_EDGES:
        raise ValueError(f"the graph takes at most {MAX_NODES} nodes and {MAX_EDGES} edges")
    index = {n.id: i for i, n in enumerate(nodes)}
    if len(index) != len(nodes):
        raise ValueError("duplicate node ids")
    links, seen = [], set()
    for edge in edges:
        if not isinstance(edge, (tuple, list)) or len(edge) != 2 or not all(isinstance(e, str) for e in edge):
            raise ValueError("each edge is an (id, id) pair")
        a, b = edge
        if a not in index or b not in index:
            raise ValueError(f"edge {(a, b)!r} links an id that does not exist")
        if a == b:
            raise ValueError(f"edge {(a, b)!r} links the node to itself")
        if (key := frozenset(edge)) in seen:
            continue  # the same pair in either order is one edge
        seen.add(key)
        links.append([index[a], index[b]])
    return index, links


class Graph(Node):
    """Graph of linked notes: nodes repel, edges pull and the simulation stops on its own when it cools.

    `Graph(nodes, edges, on_select=Notes.pick, selected=s.note)`; `edges` are id pairs `("a", "b")`.
    `on_select(state, id)` receives the id of the clicked node (or Enter on the list); `selected` highlights a node
    from state. Hovering lights up the node and its neighbors; dragging a node pins it while held; dragging the
    background pans,
    the wheel zooms at the cursor and a double click on the background fits to screen. `labels=False` hides labels (the
    hovered and selected nodes keep theirs). For screen readers and keyboard there is a hidden list of the nodes
    (`role="listbox"`, "N links"): arrows move, Enter picks.
    """

    kind = "graph"

    def __init__(
        self,
        nodes: Iterable[GraphNode],
        edges: Iterable[tuple[str, str]] = (),
        *,
        on_select: Handler | None = None,
        selected: str | None = None,
        labels: bool = True,
        height: int | str = 100,
        label: str | None = None,
        **props: Any,
    ) -> None:
        items, links = tuple(nodes), tuple(edges)
        index, pairs = _check_graph(items, links)
        if selected is not None and selected not in index:
            raise ValueError(f"selected {selected!r} is not a node of the graph")
        data = [{"id": n.id, "label": n.label, "group": n.group, "size": n.size} for n in items]
        super().__init__(nodes=data, links=pairs, selected=selected, labels=labels, label=label, height=height, **props)
        self.on("select", on_select, clean=lambda d: d if isinstance(d, str) and d in index else _unknown())


def _unknown() -> str:
    raise ValueError("unknown node")
