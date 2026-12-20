"""TreeTable: a table with tree rows."""

from __future__ import annotations

from datetime import date

from ardor import State, TableColumn, Text, TreeRow, TreeTable

from ..kit import demo, page
from ..registry import docs


def file(name: str, size: int, day: int, kind: str = "File") -> TreeRow:
    return TreeRow(name, {"name": name, "size": size, "date": date(2026, 12, day), "kind": kind})


def folder(name: str, day: int, *children: TreeRow) -> TreeRow:
    size = sum(row.cells["size"] for row in children)
    return TreeRow(name, {"name": name, "size": size, "date": date(2026, 12, day), "kind": "Folder"}, children)


FILES = (
    folder(
        "src",
        18,
        folder("ardor", 18, file("app.py", 12400, 18), file("tree.py", 31800, 17), file("theme.py", 8200, 12)),
        file("main.py", 940, 5),
    ),
    folder("docs", 14, file("guide.md", 5600, 14), file("api.md", 22100, 9)),
    file("pyproject.toml", 2300, 19),
)
COLUMNS = (
    TableColumn("name", "Name"),
    TableColumn("size", "Size", width=110, format=lambda n: f"{n / 1024:.1f} KB"),
    TableColumn("date", "Modified", width=130, format="date"),
    TableColumn("kind", "Type", width=100, badge={"Folder": "secondary"}),
)


class TreeTableState(State):
    open: tuple[str, ...] = ("src",)
    picked: str | None = "main.py"
    open_all: tuple[str, ...] = ("src", "ardor", "docs")


def treetable_basic(s):
    yield TreeTable(FILES, COLUMNS, expanded=TreeTableState.open, selected=TreeTableState.picked, label="Files")
    yield Text(
        f"Open: {', '.join(s.treetable.open) or 'none'} | selected: {s.treetable.picked}",
        muted=True,
        size="sm",
    )


def treetable_open(s):
    yield TreeTable(FILES, COLUMNS, expanded=TreeTableState.open_all, label="All open")


def treetable_local(s):
    yield TreeTable(FILES, COLUMNS, label="No state")


@docs("data", "TreeTable")
def treetable_page(s):
    yield page(
        "TreeTable",
        "A table with tree rows: indent and arrow in the first column, the rest as in `Table`.",
        demo(
            treetable_basic,
            "Folders and files",
            "Arrows: up/down move, right opens or goes to the child, left closes or goes to the parent; Enter selects.",
            width=48,
        ),
        demo(treetable_open, "Starting open", "`expanded` with the ids that start open.", width=48),
        demo(
            treetable_local,
            "No state",
            "Without `expanded` bound to a field, the page opens and closes the rows by itself.",
            width=48,
        ),
        props={
            "rows": "List of `TreeRow(id, cells, children)`; `cells` is a dict, tuple or object, as in `Table`.",
            "columns": "List of `TableColumn`; the first one carries the indent and the arrow.",
            "expanded": (
                "Open ids; bind to a state field, which the table writes on open and close. "
                "Unbound, it only sets the rows that start open and the page opens and closes them by itself."
            ),
            "selected": "Id of the selected row; bind to a state field.",
            "on_expand": "`on_expand(state, id, open)`: replaces the automatic write of `expanded`.",
            "on_select": "`on_select(state, id)`: replaces the automatic write of `selected`.",
        },
    )
