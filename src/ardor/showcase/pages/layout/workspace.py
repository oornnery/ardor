"""The Workspace page."""

from __future__ import annotations

from ardor import BarChart, Button, Markdown, Row, Table, TableColumn, Text, TextArea, Workspace

from ...components import demo, page
from ...registry import docs
from .state import DOC_ORDER, DOCS, KEEP_DOCS, SALES, WorkspaceState

NOTES = """# Release notes

Tabs hold documents. **Drag** a tab to reorder it or to move it to another pane, or right-click it for
*Split right* and *Split down*, which split only that pane.

- Middle-click or `x` closes a tab.
- `Ctrl+Tab` cycles the tabs of a pane.
- The dot marks unsaved changes.
"""


def workspace_docs(s):
    layout = s.workspace.layout
    with Row(wrap=True):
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
        Markdown("- Split a pane\n- Close its tabs until a split collapses\n- Read the notes", key="todo"),
        Table(
            SALES,
            [TableColumn("month", "Month"), TableColumn("revenue", "Revenue")],
            key="table",
            fit=True,
        ),
        BarChart([(row.month, row.revenue) for row in SALES], key="chart", label="Revenue by month"),
        tabs=DOCS.values(),
        on_change=WorkspaceState.change,
        height=130,
        width="100%",
    )
    panes = " | ".join(", ".join(pane.tabs) + f" (showing {pane.active})" for pane in layout.panes)
    yield Text(f"Panes: {panes or 'none'}", muted=True, size="sm")


def workspace_keep_alive(s):
    yield Workspace(
        s.workspace.keep_layout,
        Markdown("\n\n".join(f"## Section {n}\n\nScroll down, then switch tabs." for n in range(1, 13)), key="long"),
        TextArea(s.workspace.note, label="Draft", rows=6, key="draft"),
        tabs=KEEP_DOCS,
        keep_alive=True,
        on_change=WorkspaceState.keep_change,
        height=56,
        width="100%",
    )


def workspace_read_only(s):
    yield Workspace(
        s.workspace.layout,
        Markdown(NOTES, key="notes"),
        Text("A list lives here.", key="todo"),
        Text("A table lives here.", key="table"),
        Text("A chart lives here.", key="chart"),
        tabs=DOCS.values(),
        height=80,
        width="100%",
    )


def workspace_flush(s):
    yield Workspace(
        s.workspace.layout,
        Markdown(NOTES, key="notes"),
        Text("A list lives here.", key="todo"),
        Text("A table lives here.", key="table"),
        Text("A chart lives here.", key="chart"),
        tabs=DOCS.values(),
        variant="flush",
        tab_height="3rem",
        height=80,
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
            "Documents in nested panes",
            "A pane on the left and a column of two on the right. `on_change(state, layout)` receives a "
            "`WorkspaceLayout`; buttons call `open_doc` for a closed document.",
            width=56,
        ),
        demo(
            workspace_keep_alive,
            "Keep alive",
            "Scroll the text, type in the draft and switch tabs: the scroll and the caret stay where they were.",
            width=56,
        ),
        demo(workspace_read_only, "Read only", "Without `on_change` the tabs do not react.", width=56),
        demo(
            workspace_flush,
            "Flush, taller tabs",
            '`variant="flush"` drops the border and the radius, for a workspace that sits inside a frame of its own; '
            '`tab_height="3rem"` makes the tab strip taller.',
            width=56,
        ),
        props={
            "layout": "A `WorkspaceLayout(root)`: `root` is a `WorkspacePane(tabs, active)`, a "
            "`WorkspaceSplit(direction, children, sizes)` of panes and splits, or None. "
            "`WorkspaceLayout.flat(panes, direction, sizes)` is the row or column case. Kept in the state.",
            "children": "One node per document, with `key=<document id>`; the pane shows the child of its active tab.",
            "tabs": "`WorkspaceTab(id, title, icon, dirty, closable, keep_alive)` for each document, open or not.",
            "on_change": "Handler `(state, layout)` for activate, close, reorder, move, split and resize of "
            "any divider. Without it the workspace is read-only.",
            "keep_alive": "True keeps the documents of inactive tabs mounted but hidden, so scroll, caret and undo "
            "survive a tab switch. Off by default: every open document is built and sent on each change. "
            "`WorkspaceTab(keep_alive=...)` sets it for one document.",
            "variant": '`"card"` (default) or `"flush"`: no border and no radius.',
            "tab_height": "Height of the tab strip: px, or a CSS length like `2rem` (default `2.25rem`).",
            "empty": "Text shown when no document is open.",
            "label": "Name of the tab strips for screen readers.",
        },
        also=("WorkspaceTab", "WorkspaceLayout", "WorkspaceSplit", "WorkspacePane", "open_doc", "close_doc", "split"),
    )
