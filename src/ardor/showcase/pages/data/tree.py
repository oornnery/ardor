"""The Tree page."""

from __future__ import annotations

from ardor import Column, MenuItem, MenuSeparator, NavItem, Row, Sidebar, SidebarGroup, Text, Tree, TreeItem

from ...components import FRAME, demo, page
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


def file_actions(item: TreeItem) -> list[MenuItem]:
    new = [MenuItem("New file", key="new", icon="file-plus")] if item.children else []
    return [*new, MenuItem("Delete", key="delete", icon="trash-2", destructive=True)]


def tree_edit(s):
    yield Tree(
        s.data.files,
        expanded=DataState.files_open,
        on_move=DataState.move_file,
        menu=[MenuItem("Copy name", key="copy", icon="copy"), MenuSeparator(), MenuItem("Delete", key="delete")],
        on_menu=DataState.file_menu,
        actions=file_actions,
        on_action=DataState.file_menu,
        label="Editable files",
        width="100%",
    )
    yield Text(s.data.files_note, muted=True, size="sm")


def tree_flush(s):
    with Row(height=80, width="100%", css=FRAME):
        with Sidebar(title="Ardor", icon="layers"):
            yield NavItem("Search", icon="search")
            with SidebarGroup("Files"):
                yield Tree(PROJECT, variant="flush", expanded=DataState.expanded, label="Files in the sidebar")
        with Column(grow=True, align="center", justify="center"):
            yield Text("Rows match NavItem: height, padding and colours.", muted=True, size="sm")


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
        demo(
            tree_edit,
            "Move, menu and actions",
            "Drag a row onto another to nest it, or between two to reorder; Alt+arrows do the same. Right click or "
            "Shift+F10 opens `menu`; the ⋯ at the row's end opens `actions`, here one list per row.",
            width=22,
        ),
        demo(tree_flush, "Flush, in a sidebar", '`variant="flush"` drops the card and draws rows like `NavItem`.'),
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
            "menu": "`MenuItem`s (with `key=`), or a function of the `TreeItem` for a menu per row. Right click, "
            "Shift+F10 or the Menu key open it.",
            "on_menu": "Handler that receives `(id, key)`: the node and the item's `key=` (or its index).",
            "actions": "Like `menu`, behind a ⋯ button at the row's end, shown on hover and focus.",
            "on_action": "Handler that receives `(id, key)` for `actions`.",
            "on_move": "Turns on dragging and Alt+arrows; receives a `TreeMove(id, parent, index)`. "
            "`move.apply(items)` returns the items moved.",
            "variant": "`card` (border, 20rem cap) or `flush` (no card, rows like `NavItem`, for a `Sidebar`).",
            "max_height": "Height cap: CSS length or px.",
        },
        also=("TreeItem", "TreeMove"),
    )
