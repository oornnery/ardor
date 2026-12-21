"""The Workspace page."""

from __future__ import annotations

from ardor import BarChart, Button, Markdown, Row, Table, TableColumn, Text, Workspace

from ...components import demo, page
from ...registry import docs
from .state import DOC_ORDER, DOCS, SALES, WorkspaceState

NOTES = """# Release notes

Tabs hold documents. **Drag** a tab to reorder it or to move it to the other pane, or right-click it for
*Split right* and *Split down*.

- Middle-click or `x` closes a tab.
- `Ctrl+Tab` cycles the tabs of a pane.
- The dot marks unsaved changes.
"""


def workspace_docs(s):
    layout = s.workspace.layout
    with Row():
        for doc in DOC_ORDER:
            closed = not any(doc in pane.tabs for pane in layout.panes)
            yield Button(
                f"Open {DOCS[doc].title}",
                on_click=WorkspaceState.open,
                value=doc,
                variant="outline",
                size="sm",
                disabled=not closed,
            )
    yield Workspace(
        layout,
        Markdown(NOTES, key="notes"),
        Table(
            SALES,
            [TableColumn("month", "Month"), TableColumn("revenue", "Revenue")],
            key="table",
            fit=True,
        ),
        BarChart([(row.month, row.revenue) for row in SALES], key="chart", label="Revenue by month"),
        tabs=DOCS.values(),
        on_change=WorkspaceState.change,
        height=72,
        width="100%",
    )
    panes = " | ".join(", ".join(pane.tabs) + f" (showing {pane.active})" for pane in layout.panes)
    yield Text(f"Layout: {panes or 'no panes'}", muted=True, size="sm")


def workspace_read_only(s):
    yield Workspace(
        s.workspace.layout,
        Markdown(NOTES, key="notes"),
        Text("A table lives here.", key="table"),
        Text("A chart lives here.", key="chart"),
        tabs=DOCS.values(),
        height=40,
        width="100%",
    )


@docs("layout", "Workspace")
def workspace(s):
    yield page(
        "Workspace",
        "Document tabs in split panes, as in Obsidian or VS Code. The state keeps one layout value; every change "
        "comes back as a whole new layout, already checked.",
        demo(
            workspace_docs,
            "Documents in two panes",
            "`on_change(state, layout)` receives a `WorkspaceLayout`. Buttons call `open_doc` for a closed document.",
            width=56,
        ),
        demo(workspace_read_only, "Read only", "Without `on_change` the tabs do not react.", width=56),
        props={
            "layout": "A `WorkspaceLayout(panes, direction, sizes)`: panes of `(tabs, active)`, kept in the state.",
            "children": "One node per document, with `key=<document id>`; the pane shows the child of its active tab.",
            "tabs": "`WorkspaceTab(id, title, icon, dirty, closable)` for every document that exists, open or not.",
            "on_change": "Handler `(state, layout)` for activate, close, reorder, move, split and resize. "
            "Without it the workspace is read-only.",
            "empty": "Text shown when no document is open.",
            "label": "Name of the tab strips for screen readers.",
        },
        also=("WorkspaceTab", "WorkspaceLayout", "WorkspacePane", "open_doc", "close_doc", "split"),
    )
