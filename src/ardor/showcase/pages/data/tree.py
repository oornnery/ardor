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


def _folder(path: str, s) -> TreeItem:
    """A folder whose children exist only after `lazy_done`; the files are made up."""
    kids = ()
    if path in s.data.lazy_loaded:
        files = (TreeItem(f"{path}/{name}", name, icon="file") for name in ("index.py", "utils.py"))
        sub = (_folder(f"{path}/lib", s),) if path.count("/") < 2 else ()
        kids = (*sub, *files)
    return TreeItem(
        path,
        path.rsplit("/", 1)[-1],
        kids,
        icon="folder-open" if path in s.data.lazy_open else "folder",
        has_children=True,
        loading=path in s.data.lazy_loading,
    )


def tree_lazy(s):
    yield Tree(
        [_folder(name, s) for name in ("src", "docs", "assets")],
        expanded=DataState.lazy_open,
        on_toggle=DataState.lazy_toggle,
        label="Lazy files",
        width="100%",
    )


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
        demo(
            tree_lazy,
            "Lazy children",
            "`has_children=True` shows the arrow at once; `loading=True` shows a spinner until the children arrive.",
            width=22,
        ),
        demo(tree_closed, "Unbound", "Without state, the tree still opens, closes and selects locally.", width=22),
        props={
            "nodes": (
                "List of `TreeItem(id, label, children, icon=, has_children=, loading=)`. `icon` is a Lucide name; "
                "`has_children=True` shows the expander before the children exist; `loading=True` adds a spinner row."
            ),
            "expanded": "A field with the tuple of open ids.",
            "selected": "A field with the selected id.",
            "on_pick": "Handler that receives the id of the chosen node.",
            "on_toggle": "Handler that receives `(id, open)`.",
        },
        also=("TreeItem",),
    )
