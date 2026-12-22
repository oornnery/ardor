"""Workspace: document tabs in split panes, as in Obsidian or VS Code. The layout tree: `tree.py`."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from functools import wraps
from typing import Any, Literal, NamedTuple

from ...icons import icon_svg
from ...l10n import pick
from ...tree import Node, coerce
from ..groups import Resizable, _css_length
from .tree import (
    MIN_SIZE,
    WorkspaceLayout,
    WorkspaceNode,
    WorkspacePane,
    check_layout,
    parse_layout,
    to_wire,
    with_sizes,
)

type Handler = Callable[..., Any]


@dataclass(frozen=True, slots=True)
class WorkspaceTab:
    """Describes a document for `Workspace`: unique `id`, `title`, an optional Lucide `icon`, a `dirty` dot for
    unsaved changes, `running` for a spinner (a job in the tab; it takes the place of the dirty dot and wins over
    it) and whether the tab can be closed. `keep_alive` overrides the workspace's: True keeps the
    document mounted, hidden, while its tab is not the active one; None follows `Workspace(keep_alive=...)`."""

    id: str
    title: str
    icon: str | None = None
    dirty: bool = False
    running: bool = False
    closable: bool = True
    keep_alive: bool | None = None

    def to_json(self) -> dict[str, Any]:
        out: dict[str, Any] = {"id": self.id, "title": self.title}
        if self.icon:
            out["icon"] = icon_svg(self.icon)
        if self.dirty:
            out["dirty"] = True
        if self.running:
            out["running"] = True
        if not self.closable:
            out["closable"] = False
        return out


def _spread(handler: Handler) -> Handler:
    """Keeps the handler's name and owner, so the session finds its sub-state."""

    @wraps(handler)
    def run(state: Any, layout: WorkspaceLayout) -> Any:
        return handler(state, layout)

    return run


class _Pane(Node):
    """A pane: its tab strip and the document it shows. Built by `Workspace`."""

    kind = "workspace-pane"


class _Doc(Node):
    """One document inside its pane. It scrolls on its own, and stays mounted but hidden while it is not active."""

    kind = "workspace-doc"


class _Build(NamedTuple):
    docs: dict[str, Node]
    meta: dict[str, WorkspaceTab]
    label: str
    keep: bool
    on_split: Callable[[Resizable, tuple[int, ...]], None] | None  # None: read-only
    new_label: str | None = None  # the "+" button of each tab strip; None: no button


def _pane_docs(pane: WorkspacePane, ctx: _Build) -> list[Node]:
    """The active document, plus the kept-alive ones of the pane's tabs (in the order they were given, which does
    not change when tabs are reordered, so their elements are never moved)."""
    out = []
    for doc, child in ctx.docs.items():
        if doc not in pane.tabs:
            continue
        keep = ctx.meta[doc].keep_alive
        if doc == pane.active or (ctx.keep if keep is None else keep):
            out.append(_Doc(child, key=f"doc-{doc}", active=doc == pane.active))
    return out


def _build(node: WorkspaceNode, path: tuple[int, ...], ctx: _Build) -> Node:
    """The nodes of a pane or a split; `path` is the child indexes from the root and names it in the page."""
    name = "".join(f"-{i}" for i in path)
    if isinstance(node, WorkspacePane):
        return _Pane(
            *_pane_docs(node, ctx),
            key=f"pane{name}",
            path=list(path),
            tabs=[ctx.meta[doc].to_json() for doc in node.tabs],
            active=node.active,
            editable=True if ctx.on_split else None,
            label=ctx.label,
            new_label=ctx.new_label,
            new_icon=icon_svg("plus") if ctx.new_label else None,
        )
    box = Resizable(
        *(_build(child, (*path, i), ctx) for i, child in enumerate(node.children)),
        key=f"split{name}",
        sizes=node.sizes or None,
        minimum=MIN_SIZE,
        orientation=node.direction,
    )
    if ctx.on_split:
        ctx.on_split(box, path)
    return box


def _on_split(on_change: Handler, layout: WorkspaceLayout, meta: dict[str, WorkspaceTab]) -> Callable[..., None]:
    """Binds the sizes of a split, once its divider is released, to `on_change` as a whole new layout."""

    def bind(box: Resizable, path: tuple[int, ...]) -> None:
        def resized(data: Any) -> WorkspaceLayout:
            if not isinstance(data, list):
                raise ValueError("invalid sizes")
            return check_layout(with_sizes(layout, path, tuple(data)), meta)

        box.on("change", _spread(on_change), clean=resized)

    return bind


class Workspace(Node):
    """Document tabs in split panes. `tabs` describes every document that exists; `layout` says which are open
    and where; each child has `key=<document id>` and is shown in the pane whose active tab it is.

    `Workspace(s.layout, Markdown(text, key="notes"), Table(rows, key="data"), tabs=TABS, on_change=Docs.change)`

    The layout is a tree, as in VS Code: `WorkspaceLayout(WorkspaceSplit("horizontal", (left, WorkspaceSplit(
    "vertical", (top, bottom)))))` with `WorkspacePane(tabs, active)` leaves. Click activates a tab, middle-click or
    x closes it, drag reorders it inside a pane or moves it to another pane (drop on a pane's right or bottom edge
    to split that pane), and the tab's context menu has Split right and Split down, which split only that pane.
    Every change calls `on_change(state, layout)` with the whole new `WorkspaceLayout`, already checked: known
    documents, none twice, active tab in its pane, at most `MAX_PANES` panes and `MAX_DEPTH` splits deep, tabs
    marked not closable kept. An empty pane goes away and a split left with one child becomes that child.
    `keep_alive=True` (or `WorkspaceTab(keep_alive=True)` for one document) keeps the documents of inactive tabs
    mounted but hidden, so their scroll, caret and undo survive a tab switch; it costs the render and the
    memory of every open document, so it is off by default. A document moved to another pane or split is
    mounted again (the tree diff matches children of the same parent only); closing a tab unmounts it.
    Without `on_change` the workspace is read-only. Keyboard on a tab: arrows, Home and End move between tabs,
    Delete or Ctrl+W closes, Ctrl+Tab and Ctrl+Shift+Tab cycle the tabs of the pane.
    `on_new(state, pane)` draws a "+" button after the last tab of each pane; `pane` is the number of the pane in
    reading order, as `open_doc(layout, doc_id, pane)` takes it. Without it there is no button.
    `open_doc`, `close_doc` and `split` give the new layout for buttons and menus of your own.
    `variant="flush"` drops the border and the radius (default "card"); `tab_height=` (px, or a CSS length like
    `"2rem"`) sets the tab strip's height, 2.25rem by default.
    """

    kind = "workspace"

    def __init__(
        self,
        layout: WorkspaceLayout,
        *children: Any,
        tabs: Iterable[WorkspaceTab] = (),
        on_change: Handler | None = None,
        on_new: Handler | None = None,
        empty: str | None = None,
        label: str | None = None,
        keep_alive: bool = False,
        variant: Literal["card", "flush"] = "card",
        tab_height: float | str | None = None,
        **props: Any,
    ) -> None:
        if variant not in ("card", "flush"):
            raise ValueError(f"Workspace: variant must be 'card' or 'flush', got {variant!r}")
        meta = {t.id: t for t in tabs}
        check_layout(layout, meta)
        docs = {}
        for child in map(coerce, children):
            if child.key is None:
                raise TypeError("Workspace: every child needs key=<document id>")
            docs[str(child.key)] = child
        pinned = {doc for pane in layout.panes for doc in pane.tabs if not meta[doc].closable}

        label, empty = pick(label, "workspace.label"), pick(empty, "workspace.empty")
        ctx = _Build(
            docs,
            meta,
            label,
            keep_alive,
            _on_split(on_change, layout, meta) if on_change else None,
            pick(None, "workspace.new_tab") if on_new else None,
        )
        super().__init__(
            *([_build(layout.root, (), ctx)] if layout.root is not None else []),
            layout={"root": to_wire(layout.root)},
            empty=empty,
            label=label,
            variant=variant,
            tab_height=_css_length(tab_height, "Workspace: tab_height"),
            **props,
        )
        if on_change is not None:

            def changed(data: Any) -> WorkspaceLayout:
                new = parse_layout(data)
                if not pinned <= {doc for pane in new.panes for doc in pane.tabs}:
                    raise ValueError("Workspace: a tab that cannot be closed was dropped")
                return check_layout(new, meta)

            self.on("change", _spread(on_change), clean=changed)
        if on_new is not None:
            count = len(layout.panes)

            def new_pane(data: Any) -> int:
                if type(data) is not int or not 0 <= data < count:
                    raise ValueError("Workspace: invalid pane")
                return data

            self.on("new", on_new, clean=new_pane)
