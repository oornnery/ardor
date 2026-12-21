"""The FlowEditor page."""

from __future__ import annotations

from ardor import Badge, Button, Card, FlowEditor, FlowNode, Row, Text

from ...components import demo, page
from ...registry import docs
from .state import EDGES, NODES, FlowState

PALETTE = (
    ("trigger", "Schedule", "clock"),
    ("action", "Call API", "globe"),
    FlowNode("template", "Send email", 0, 0, "action", "mail", "Notifies whoever needs to know"),
    FlowNode("template", "Has error?", 0, 0, "condition", None, "Branches the flow", outputs=("yes", "no")),
    ("output", "End", "flag"),
)


def flow_basic(s):
    with Row(gap=2):
        yield Button("Run", on_click=FlowState.run_all, disabled=s.flow.running)
        yield Button("Arrange", variant="outline", on_click=FlowState.tidy)
    yield FlowEditor(
        s.flow.nodes,
        s.flow.edges,
        on_change=FlowState.change,
        on_select=FlowState.select,
        on_run=FlowState.run_one,
        palette=PALETTE,
        label="Automation flow",
        height=100,
        key="flow-demo",
    )
    with Card(pad=4, gap=1, width="100%", key="flow-panel"):
        yield from flow_panel(s)
    yield Text(s.flow.last, muted=True, size="sm")


def flow_panel(s):
    node = next((n for n in s.flow.nodes if n.id == s.flow.selected), None)
    if node is None:
        yield Text("Select a node.", muted=True, size="sm")
        return
    with Row(gap=2, align="center"):
        yield Text(node.title, weight="semibold")
        yield Badge(node.kind, tone="secondary")
    yield Text(node.description or "No description.", muted=True, size="sm")
    ports = f"Inputs: {', '.join(node.inputs) or 'none'} · outputs: {', '.join(node.outputs) or 'none'}"
    yield Text(f"{ports} · status: {node.status or 'idle'}", size="sm")


def flow_readonly(s):
    yield FlowEditor(NODES, EDGES, readonly=True, height=70, label="Read-only flow")


@docs("flow", "FlowEditor")
def flow_editor(s):
    yield page(
        "FlowEditor",
        "A flow editor of nodes linked by wires, in the style of visual automation tools. Drag the nodes, "
        "connect the ports, zoom and pan the canvas; Python receives each change already validated.",
        demo(
            flow_basic,
            "Automation",
            "Drag a node header; pull from an output port to an input one to connect (it refuses to connect a node "
            "to itself, repeat a wire or close a cycle); click a wire and press Delete; Shift or the rectangle (Shift "
            'and drag the background) select several; Ctrl+wheel zooms; Ctrl+Z undoes. "Add" (or double-click '
            "the background) creates a node; "
            "double-click a title to rename it and a wire to edit its label (F2 on the keyboard). Keyboard: Tab "
            "between nodes, arrows move, C connects.",
        ),
        demo(flow_readonly, "Read-only", "With `readonly=True` the canvas only pans, zooms and selects."),
        props={
            "nodes": "Tuple of `FlowNode(id, title, x, y, kind, icon, description, inputs, outputs, status)`.",
            "edges": "Tuple of `FlowEdge(id, source, target, source_port, target_port, label)`.",
            "on_change": "Handler `(state, change)`: a validated `FlowChange(nodes, edges)`; write both fields.",
            "on_select": "Handler `(state, id)` with the chosen node (or `None` if none or several).",
            "palette": 'Templates for the "Add" menu: `FlowNode` (id and position do not count) '
            "or `(kind, title, icon)`.",
            "on_run": "Handler `(state, id)` for the ▶ button of each node; without it the button is hidden.",
            "readonly": "`True` makes the flow view-only.",
            "height": "Canvas height (spacing scale or CSS).",
            "label": "Editor name for screen readers.",
        },
        also=("FlowNode", "FlowEdge", "FlowChange", "auto_layout"),
    )
