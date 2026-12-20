"""The ContextMenu page."""

from __future__ import annotations

from ardor import Badge, Column, ContextMenu, MenuItem, MenuSeparator, MenuSub, Row, Text

from ...components import demo, page
from ...registry import docs
from .state import OverlayState

CONTEXT_BOX = {
    "width": "100%",
    "height": "8rem",
    "border": "1px dashed color-mix(in oklab, var(--muted-foreground) 45%, transparent)",
    "border-radius": "var(--radius)",
}


def context_basic(s):
    with ContextMenu(
        items=[
            MenuItem("Open", OverlayState.pick, "Open", icon="folder-open", shortcut="Enter"),
            MenuItem("Copy link", OverlayState.pick, "Link copied", icon="link"),
            MenuSub(
                "Open with",
                [
                    MenuItem("Editor", OverlayState.pick, "Editor"),
                    MenuItem("Browser", OverlayState.pick, "Browser"),
                ],
            ),
            MenuSeparator(),
            MenuItem("Delete", OverlayState.pick, "Deleted", icon="trash-2", destructive=True),
        ]
    ):
        yield Column(
            Text("Right-click here", muted=True, size="sm"),
            align="center",
            justify="center",
            css=CONTEXT_BOX,
        )
    yield Text(f"Chosen: {s.overlay.picked or 'none'}", muted=True, size="sm")


def context_toggle(s):
    mark = "Remove from favorites" if s.overlay.bookmarked else "Add to favorites"
    with ContextMenu(items=[MenuItem(mark, OverlayState.toggle_bookmark, icon="star")]):
        yield Row(
            Text("report-q4.pdf", weight="medium"),
            Badge("Favorite", tone="success") if s.overlay.bookmarked else None,
            gap=2,
            align="center",
            justify="center",
            css=CONTEXT_BOX,
        )


@docs("overlay", "ContextMenu")
def context_menu(s):
    yield page(
        "ContextMenu",
        "A right-click menu over any area. The items are the same as `DropdownMenu`.",
        demo(context_basic, "Default", width=24),
        demo(context_toggle, "Items that change with the state", "The items are recomputed on each render.", width=24),
        props={"items": "List of `MenuItem`, `MenuLabel` and `MenuSeparator`."},
    )
