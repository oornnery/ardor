"""The Tree page."""

from __future__ import annotations

from ardor import Text, Tree, TreeItem

from ...components import demo, page
from ...registry import docs
from .state import DataState

PROJECT = (
    TreeItem(
        "src",
        "src",
        [
            TreeItem("app", "app", [TreeItem("main", "main.py"), TreeItem("views", "views.py")]),
            TreeItem("models", "models.py"),
        ],
    ),
    TreeItem("tests", "tests", [TreeItem("t1", "test_views.py"), TreeItem("t2", "test_models.py")]),
    TreeItem("readme", "README.md"),
)


def tree_basic(s):
    yield Tree(PROJECT, expanded=DataState.expanded, selected=DataState.tree_sel, label="Project", width="100%")
    yield Text(f"Selected: {s.data.tree_sel or 'nothing'}", muted=True, size="sm")


def tree_handler(s):
    yield Tree(PROJECT, on_pick=DataState.pick_node, label="Files", width="100%")
    yield Text(f"Clicked: {s.data.tree_sel}", muted=True, size="sm")


def tree_closed():
    yield Tree(PROJECT[:2], label="Folders", width="100%")


@docs("data", "Tree")
def tree_page(s):
    yield page(
        "Tree",
        "An accessible tree: arrows navigate, Enter picks, right and left open and close.",
        demo(
            tree_basic,
            "With state",
            "`expanded` and `selected` bind to fields; the state knows what is open.",
            width=22,
        ),
        demo(tree_handler, "With a handler", "`on_pick` receives the node id.", width=22),
        demo(tree_closed, "Unbound", "Without state, the tree still opens, closes and selects locally.", width=22),
        props={
            "nodes": "List of `TreeItem(id, label, children)`.",
            "expanded": "A field with the tuple of open ids.",
            "selected": "A field with the selected id.",
            "on_pick": "Handler that receives the id of the chosen node.",
            "on_toggle": "Handler that receives `(id, open)`.",
        },
        also=("TreeItem",),
    )
