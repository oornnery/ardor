"""The layout tree of `Workspace`: panes and splits, the pure helpers that change it, and its validation."""

from __future__ import annotations

import math
from collections.abc import Callable, Collection, Iterable, Iterator
from dataclasses import dataclass, replace
from itertools import count
from typing import Any, Literal, NamedTuple

type Direction = Literal["horizontal", "vertical"]

MAX_PANES = 8
MAX_DEPTH = 4  # splits inside splits
MIN_SIZE = 10.0  # percent of its split every child keeps
DIRECTIONS = ("horizontal", "vertical")


class WorkspacePane(NamedTuple):
    """A leaf: the ids of its tabs, left to right, and the id of the one showing."""

    tabs: tuple[str, ...]
    active: str


@dataclass(frozen=True, slots=True)
class WorkspaceSplit:
    """Children side by side (`"horizontal"`) or one over the other (`"vertical"`): panes or more splits.
    `sizes` are percentages, one per child, adding up to 100 (empty means equal). Plain `(tabs, active)` tuples
    work as panes."""

    direction: Direction
    children: tuple[WorkspacePane | WorkspaceSplit, ...]
    sizes: tuple[float, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "children", tuple(_node(c) for c in self.children))
        object.__setattr__(self, "sizes", tuple(self.sizes))


type WorkspaceNode = WorkspacePane | WorkspaceSplit


def _node(value: Any) -> WorkspaceNode:
    return value if isinstance(value, WorkspaceSplit) else WorkspacePane(tuple(value[0]), value[1])


@dataclass(frozen=True, slots=True)
class WorkspaceLayout:
    """What the state keeps: `root` is a `WorkspacePane`, a `WorkspaceSplit` of panes and splits, or None when
    nothing is open. `WorkspaceLayout.flat(panes, direction, sizes)` builds the case of panes side by side."""

    root: WorkspaceNode | None = None

    def __post_init__(self) -> None:
        if self.root is not None:
            object.__setattr__(self, "root", _node(self.root))

    @classmethod
    def flat(
        cls, panes: Iterable[Any] = (), direction: Direction = "horizontal", sizes: Iterable[float] = ()
    ) -> WorkspaceLayout:
        """Panes in one row (`"horizontal"`) or one column (`"vertical"`), as in `Workspace` before nesting."""
        return cls(_map(WorkspaceSplit(direction, tuple(panes), tuple(sizes)), lambda pane: pane))

    @property
    def panes(self) -> tuple[WorkspacePane, ...]:
        """The panes in reading order: left to right, top to bottom."""
        return tuple(_panes(self.root)) if self.root is not None else ()


def _panes(node: WorkspaceNode) -> Iterator[WorkspacePane]:
    if isinstance(node, WorkspacePane):
        yield node
    else:
        for child in node.children:
            yield from _panes(child)


# ---------------------------------------------------------------- pure helpers


def _map(node: WorkspaceNode, fn: Callable[[WorkspacePane], WorkspaceNode | None]) -> WorkspaceNode | None:
    """Rebuilds the tree with `fn` applied to every pane. A pane `fn` turns into None goes away, a split left with
    one child becomes that child, a split inside a split of its own direction is merged into it. Sizes are kept
    only for splits whose children did not change in number."""
    if isinstance(node, WorkspacePane):
        return fn(node)
    kids: list[WorkspaceNode] = []
    merged = False
    for child in node.children:
        kid = _map(child, fn)
        if isinstance(kid, WorkspaceSplit) and kid.direction == node.direction:
            kids.extend(kid.children)
            merged = True
        elif kid is not None:
            kids.append(kid)
    if len(kids) < 2:
        return kids[0] if kids else None
    kept = not merged and len(kids) == len(node.children)
    return replace(node, children=tuple(kids), sizes=node.sizes if kept else ())


def _without(pane: WorkspacePane, doc_id: str) -> WorkspacePane | None:
    """The pane after closing `doc_id`: a neighbor tab takes over if it was showing; None when it was the last."""
    tabs = tuple(t for t in pane.tabs if t != doc_id)
    if not tabs:
        return None
    if pane.active != doc_id:
        return WorkspacePane(tabs, pane.active)
    return WorkspacePane(tabs, tabs[min(pane.tabs.index(doc_id), len(tabs) - 1)])


def _is_open(layout: WorkspaceLayout, doc_id: str) -> bool:
    return any(doc_id in pane.tabs for pane in layout.panes)


def open_doc(layout: WorkspaceLayout, doc_id: str, pane: int | None = None) -> WorkspaceLayout:
    """Show `doc_id`: activate it where it is open, otherwise add it to pane number `pane` in reading order (the
    first one by default; an empty layout gets a pane for it)."""
    if layout.root is None:
        return WorkspaceLayout(WorkspacePane((doc_id,), doc_id))
    panes = len(layout.panes)
    at = 0 if pane is None else pane
    if not 0 <= at < panes:
        raise ValueError(f"open_doc: pane must be between 0 and {panes - 1}")
    seen = count()

    def show(p: WorkspacePane) -> WorkspacePane:
        if doc_id in p.tabs:
            return p._replace(active=doc_id)
        return WorkspacePane((*p.tabs, doc_id), doc_id) if next(seen) == at and not is_open else p

    is_open = _is_open(layout, doc_id)
    return WorkspaceLayout(_map(layout.root, show))


def close_doc(layout: WorkspaceLayout, doc_id: str) -> WorkspaceLayout:
    """Close `doc_id`; the last tab of a pane takes the pane away, and a split left with one child becomes that
    child. A doc that is not open changes nothing."""
    if layout.root is None or not _is_open(layout, doc_id):
        return layout
    return WorkspaceLayout(_map(layout.root, lambda p: _without(p, doc_id) if doc_id in p.tabs else p))


def split(layout: WorkspaceLayout, doc_id: str, direction: Direction = "horizontal") -> WorkspaceLayout:
    """Move `doc_id` into a new pane next to its own, in `direction` (`"horizontal"` is a split right, `"vertical"` a
    split down). Only that pane splits: next to it when its split already has this direction, otherwise inside a
    new split. A pane with a single tab cannot split: nothing changes."""
    if direction not in DIRECTIONS:
        raise ValueError(f"split: direction must be one of {', '.join(DIRECTIONS)}")
    if layout.root is None or not _is_open(layout, doc_id):
        raise ValueError(f"split: {doc_id!r} is not open")

    def divide(p: WorkspacePane) -> WorkspaceNode:
        rest = _without(p, doc_id) if doc_id in p.tabs else None
        return p if rest is None else WorkspaceSplit(direction, (rest, WorkspacePane((doc_id,), doc_id)))

    out = WorkspaceLayout(_map(layout.root, divide))
    return check_layout(out, {d for p in out.panes for d in p.tabs})


def with_sizes(layout: WorkspaceLayout, path: tuple[int, ...], sizes: tuple[float, ...]) -> WorkspaceLayout:
    """`layout` with the sizes of the split at `path` (child indexes from the root) replaced."""

    def put(node: WorkspaceNode, rest: tuple[int, ...]) -> WorkspaceNode:
        if not isinstance(node, WorkspaceSplit):
            raise ValueError("Workspace: sizes of something that is not a split")
        if not rest:
            return replace(node, sizes=sizes)
        kids = list(node.children)
        kids[rest[0]] = put(kids[rest[0]], rest[1:])
        return replace(node, children=tuple(kids))

    if layout.root is None:
        raise ValueError("Workspace: nothing to resize")
    return WorkspaceLayout(put(layout.root, path))


# ---------------------------------------------------------------- validation


def _is_size(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _check_shape(layout: WorkspaceLayout) -> None:
    if len(layout.panes) > MAX_PANES:
        raise ValueError(f"Workspace: at most {MAX_PANES} panes")


def _check_node(node: WorkspaceNode, known: Collection[str], seen: set[str], depth: int) -> None:
    if isinstance(node, WorkspacePane):
        if not node.tabs or node.active not in node.tabs:
            raise ValueError("Workspace: every pane needs tabs and its active tab among them")
        for doc in node.tabs:
            if not isinstance(doc, str) or doc not in known or doc in seen:
                raise ValueError(f"Workspace: unknown or repeated document {doc!r}")
            seen.add(doc)
        return
    if node.direction not in DIRECTIONS or len(node.children) < 2 or depth >= MAX_DEPTH:
        raise ValueError(f"Workspace: a split has a direction, two children or more and sits at most {MAX_DEPTH} deep")
    sizes = node.sizes
    if sizes and (
        len(sizes) != len(node.children)
        or not all(_is_size(n) and n >= MIN_SIZE for n in sizes)
        or abs(sum(sizes) - 100) > 0.5
    ):
        raise ValueError("Workspace: sizes must be one finite percentage per child, adding up to 100")
    for child in node.children:
        _check_node(child, known, seen, depth + 1)


def check_layout(layout: WorkspaceLayout, known: Collection[str]) -> WorkspaceLayout:
    """`layout` itself when it is sound; `ValueError` otherwise: only known documents, none twice, each pane with
    tabs and its active one among them, each split with two children or more, sizes that are finite and add up to
    100, at most `MAX_PANES` panes and `MAX_DEPTH` splits deep."""
    if layout.root is not None:
        _check_node(layout.root, known, set(), 0)
        _check_shape(layout)
    return layout


# ---------------------------------------------------------------- the wire format


def to_wire(node: WorkspaceNode | None) -> dict[str, Any] | None:
    """A pane as `{"tabs", "active"}`, a split as `{"direction", "children", "sizes"}`: what the page gets."""
    if node is None:
        return None
    if isinstance(node, WorkspacePane):
        return {"tabs": list(node.tabs), "active": node.active}
    return {"direction": node.direction, "children": [to_wire(c) for c in node.children], "sizes": list(node.sizes)}


def _parse_node(data: Any, depth: int) -> WorkspaceNode:
    if not isinstance(data, dict):
        raise ValueError("invalid layout node")
    if "children" not in data:
        if not isinstance(data.get("tabs"), list) or not isinstance(data.get("active"), str):
            raise ValueError("invalid pane")
        return WorkspacePane(tuple(data["tabs"]), data["active"])
    kids, sizes = data["children"], data.get("sizes", [])
    if depth >= MAX_DEPTH or not isinstance(kids, list) or not isinstance(sizes, list):
        raise ValueError("invalid split")
    return WorkspaceSplit(data.get("direction"), tuple(_parse_node(c, depth + 1) for c in kids), tuple(sizes))


def parse_layout(data: Any) -> WorkspaceLayout:
    """The layout the page sends: `{"root": <node or null>}`; `ValueError` when it is not that shape."""
    if not isinstance(data, dict) or "root" not in data:
        raise ValueError("invalid layout")
    return WorkspaceLayout(None if data["root"] is None else _parse_node(data["root"], 0))
