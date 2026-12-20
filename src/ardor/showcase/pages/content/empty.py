"""The Empty page."""

from __future__ import annotations

from ardor import Button, Empty, Item

from ...components import demo, page
from ...registry import docs
from .state import ContentState


def empty_basic(s):
    if s.content.has_project:
        yield Item(title="my-project", description="Just created", icon="folder", variant="outline", actions=[
            Button("Delete", size="sm", variant="outline", on_click=ContentState.remove_project)])  # fmt: skip
        return
    yield Empty(
        Button("New project", icon="plus", on_click=ContentState.add_project),
        icon="folder-open",
        title="No projects yet",
        description="Create the first project to get started.",
    )


def empty_search():
    yield Empty(
        Button("Clear filters", variant="outline"),
        icon="search-x",
        title="Nothing found",
        description="No order matches “overdue”. Try another term.",
    )


def empty_plain():
    yield Empty(icon="inbox", title="Inbox empty")


@docs("content", "Empty")
def empty_page(s):
    yield page(
        "Empty",
        "Empty state: what to show when there is nothing yet, with a way out of it.",
        demo(empty_basic, "With an action", "The children (a button) go below the description.", width=30),
        demo(empty_search, "Search with no result", width=30),
        demo(empty_plain, "Minimal", "Just icon and title.", width=30),
        props={
            "icon": "Lucide icon on top.",
            "title": "The main line.",
            "description": "A short explanation.",
        },
    )
