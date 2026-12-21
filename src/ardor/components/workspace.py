"""Workspace: document tabs in split panes, as in Obsidian or VS Code."""

from __future__ import annotations

import math
from collections.abc import Callable, Collection, Iterable, Sequence
from dataclasses import dataclass, replace
from functools import wraps
from typing import Any, Literal, NamedTuple

from ..icons import icon_svg
from ..tree import Node, coerce
from .groups import Resizable

type Handler = Callable[..., Any]
type Direction = Literal["horizontal", "vertical"]

MAX_PANES = 4
MIN_SIZE = 10.0  # percent of the workspace every pane keeps
DIRECTIONS = ("horizontal", "vertical")


@dataclass(frozen=True, slots=True)
class WorkspaceTab:
    """Describes a document for `Workspace`: unique `id`, `title`, an optional Lucide `icon`, a `dirty` dot for
    unsaved changes and whether the tab can be closed."""

    id: str
    title: str
    icon: str | None = None
    dirty: bool = False
    closable: bool = True

    def to_json(self) -> dict[str, Any]:
        out: dict[str, Any] = {"id": self.id, "title": self.title}
        if self.icon:
            out["icon"] = icon_svg(self.icon)
        if self.dirty:
            out["dirty"] = True
        if not self.closable:
            out["closable"] = False
        return out


class WorkspacePane(NamedTuple):
    """One pane: the ids of its tabs, left to right, and the id of the one showing."""

    tabs: tuple[str, ...]
    active: str


@dataclass(frozen=True, slots=True)
class WorkspaceLayout:
    """What the state keeps: the panes in order, the `direction` they sit in (all panes share it) and their `sizes`
    in percent (empty means equal). Plain `(tabs, active)` tuples work as panes."""

    panes: tuple[WorkspacePane, ...] = ()
    direction: Direction = "horizontal"
    sizes: tuple[float, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "panes", tuple(WorkspacePane(tuple(tabs), active) for tabs, active in self.panes))
        object.__setattr__(self, "sizes", tuple(self.sizes))


# ---------------------------------------------------------------- pure helpers


def _where(layout: WorkspaceLayout, doc_id: str) -> int | None:
    return next((i for i, pane in enumerate(layout.panes) if doc_id in pane.tabs), None)


def _put(layout: WorkspaceLayout, at: int, pane: WorkspacePane) -> WorkspaceLayout:
    return replace(layout, panes=(*layout.panes[:at], pane, *layout.panes[at + 1 :]))


def _without(pane: WorkspacePane, doc_id: str) -> WorkspacePane | None:
    """The pane after closing `doc_id`: a neighbor tab takes over if it was showing; None when it was the last."""
    tabs = tuple(t for t in pane.tabs if t != doc_id)
    if not tabs:
        return None
    if pane.active != doc_id:
        return WorkspacePane(tabs, pane.active)
    return WorkspacePane(tabs, tabs[min(pane.tabs.index(doc_id), len(tabs) - 1)])


def open_doc(layout: WorkspaceLayout, doc_id: str) -> WorkspaceLayout:
    """Show `doc_id`: activate it where it is open, otherwise add it to the first pane (or the first pane ever)."""
    at = _where(layout, doc_id)
    if at is not None:
        return _put(layout, at, layout.panes[at]._replace(active=doc_id))
    if not layout.panes:
        return replace(layout, panes=(WorkspacePane((doc_id,), doc_id),), sizes=())
    return _put(layout, 0, WorkspacePane((*layout.panes[0].tabs, doc_id), doc_id))


def close_doc(layout: WorkspaceLayout, doc_id: str) -> WorkspaceLayout:
    """Close `doc_id`; the last tab of a pane takes the pane away. A doc that is not open changes nothing."""
    at = _where(layout, doc_id)
    if at is None:
        return layout
    rest = _without(layout.panes[at], doc_id)
    if rest is not None:
        return _put(layout, at, rest)
    return replace(layout, panes=(*layout.panes[:at], *layout.panes[at + 1 :]), sizes=())


def split(layout: WorkspaceLayout, doc_id: str, direction: Direction = "horizontal") -> WorkspaceLayout:
    """Move `doc_id` into a new pane after its own, in `direction` (`"horizontal"` is a split right, `"vertical"` a
    split down). A pane with a single tab cannot split: nothing changes."""
    if direction not in DIRECTIONS:
        raise ValueError(f"split: direction must be one of {', '.join(DIRECTIONS)}")
    at = _where(layout, doc_id)
    if at is None:
        raise ValueError(f"split: {doc_id!r} is not open")
    rest = _without(layout.panes[at], doc_id)
    if rest is None:
        return layout
    if len(layout.panes) >= MAX_PANES:
        raise ValueError(f"split: at most {MAX_PANES} panes")
    panes = (*layout.panes[:at], rest, WorkspacePane((doc_id,), doc_id), *layout.panes[at + 1 :])
    return WorkspaceLayout(panes, direction)


# ---------------------------------------------------------------- validation


def _is_size(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def check_layout(layout: WorkspaceLayout, known: Collection[str]) -> WorkspaceLayout:
    """`layout` itself when it is sound; `ValueError` otherwise: only known documents, none twice, each pane with
    tabs and its active one among them, at most `MAX_PANES` panes, sizes that are finite and add up to 100."""
    if layout.direction not in DIRECTIONS or len(layout.panes) > MAX_PANES:
        raise ValueError(f"Workspace: direction {' or '.join(DIRECTIONS)}, at most {MAX_PANES} panes")
    seen: set[str] = set()
    for pane in layout.panes:
        if not pane.tabs or pane.active not in pane.tabs:
            raise ValueError("Workspace: every pane needs tabs and its active tab among them")
        for doc in pane.tabs:
            if not isinstance(doc, str) or doc not in known or doc in seen:
                raise ValueError(f"Workspace: unknown or repeated document {doc!r}")
            seen.add(doc)
    sizes = layout.sizes
    if sizes and (
        len(sizes) != len(layout.panes)
        or not all(_is_size(n) and n >= MIN_SIZE for n in sizes)
        or abs(sum(sizes) - 100) > 0.5
    ):
        raise ValueError("Workspace: sizes must be one finite percentage per pane, adding up to 100")
    return layout


def _parse(data: Any) -> WorkspaceLayout:
    """The layout the page sends: `{"panes": [{"tabs": [...], "active": ...}], "direction": ...}`."""
    if not isinstance(data, dict) or not isinstance(data.get("panes"), list):
        raise ValueError("invalid layout")
    panes = []
    for pane in data["panes"]:
        if (
            not isinstance(pane, dict)
            or not isinstance(pane.get("tabs"), list)
            or not isinstance(pane.get("active"), str)
        ):
            raise ValueError("invalid pane")
        panes.append(WorkspacePane(tuple(pane["tabs"]), pane["active"]))
    return WorkspaceLayout(tuple(panes), data.get("direction"))


def _spread(handler: Handler) -> Handler:
    """Keeps the handler's name and owner, so the session finds its sub-state."""

    @wraps(handler)
    def run(state: Any, layout: WorkspaceLayout) -> Any:
        return handler(state, layout)

    return run


# ---------------------------------------------------------------- component


class _Pane(Node):
    """A pane: its tab strip and the document it shows. Built by `Workspace`."""

    kind = "workspace-pane"


class Workspace(Node):
    """Document tabs in split panes. `tabs` describes every document that exists; `layout` says which are open
    and where; each child has `key=<document id>` and is shown in the pane whose active tab it is.

    `Workspace(s.layout, Markdown(text, key="notes"), Table(rows, key="data"), tabs=TABS, on_change=Docs.change)`

    Click activates a tab, middle-click or x closes it, drag reorders it inside a pane or moves it to another pane
    (drop on a pane's right or bottom edge to split), and the tab's context menu has Split right and Split down.
    Every change calls `on_change(state, layout)` with the whole new `WorkspaceLayout`, already checked: known
    documents, none twice, active tab in its pane, at most `MAX_PANES` panes, tabs marked not closable kept.
    Without `on_change` the workspace is read-only. Keyboard on a tab: arrows, Home and End move between tabs,
    Delete or Ctrl+W closes, Ctrl+Tab and Ctrl+Shift+Tab cycle the tabs of the pane.
    `open_doc`, `close_doc` and `split` give the new layout for buttons and menus of your own.
    """

    kind = "workspace"

    def __init__(
        self,
        layout: WorkspaceLayout,
        *children: Any,
        tabs: Iterable[WorkspaceTab] = (),
        on_change: Handler | None = None,
        empty: str = "No open documents",
        label: str = "Documents",
        **props: Any,
    ) -> None:
        meta = {t.id: t for t in tabs}
        check_layout(layout, meta)
        docs = {}
        for child in map(coerce, children):
            if child.key is None:
                raise TypeError("Workspace: every child needs key=<document id>")
            docs[str(child.key)] = child
        panes = [
            _Pane(
                *([docs[pane.active]] if pane.active in docs else []),
                key=f"pane-{i}",
                index=i,
                tabs=[meta[doc].to_json() for doc in pane.tabs],
                active=pane.active,
                editable=True if on_change else None,
                label=label,
            )
            for i, pane in enumerate(layout.panes)
        ]
        body: Sequence[Node] = panes
        if len(panes) > 1:
            body = [Resizable(*panes, sizes=layout.sizes or None, minimum=MIN_SIZE, orientation=layout.direction)]
        super().__init__(
            *body,
            layout={
                "panes": [{"tabs": p.tabs, "active": p.active} for p in layout.panes],
                "direction": layout.direction,
            },
            empty=empty,
            label=label,
            **props,
        )
        if on_change is not None:
            self._bind(on_change, layout, meta, body[0] if len(panes) > 1 else None)

    def _bind(self, on_change: Handler, layout: WorkspaceLayout, meta: dict[str, WorkspaceTab], resizable: Any) -> None:
        pinned = {doc for pane in layout.panes for doc in pane.tabs if not meta[doc].closable}

        def changed(data: Any) -> WorkspaceLayout:
            new = _parse(data)
            if len(new.panes) == len(layout.panes):
                new = replace(new, sizes=layout.sizes)
            kept = {doc for pane in new.panes for doc in pane.tabs}
            if not pinned <= kept:
                raise ValueError("Workspace: a tab that cannot be closed was dropped")
            return check_layout(new, meta)

        def resized(data: Any) -> WorkspaceLayout:
            if not isinstance(data, list):
                raise ValueError("invalid sizes")
            return check_layout(replace(layout, sizes=tuple(data)), meta)

        self.on("change", _spread(on_change), clean=changed)
        if resizable is not None:
            resizable.on("change", _spread(on_change), clean=resized)
