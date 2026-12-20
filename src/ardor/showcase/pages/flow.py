"""FlowEditor: a flow editor of nodes linked by wires."""

from __future__ import annotations

import asyncio
from dataclasses import replace

from ardor import (
    Badge,
    Button,
    Card,
    FlowChange,
    FlowEdge,
    FlowEditor,
    FlowNode,
    Row,
    State,
    Text,
    auto_layout,
    toast,
)

from ..kit import demo, page
from ..registry import docs

NODES = (
    FlowNode("hook", "Webhook received", 0, 40, "trigger", "globe", "POST /orders"),
    FlowNode("cond", "Amount over 100?", 280, 40, "condition", None, "Large or small order", outputs=("yes", "no")),
    FlowNode("mail", "Send email", 560, -40, "action", "mail", "Notifies the sales team"),
    FlowNode("log", "Write to log", 560, 140, "action", "database", "Stores the order"),
)
EDGES = (
    FlowEdge("e1", "hook", "cond"),
    FlowEdge("e2", "cond", "mail", "yes", label="yes"),
    FlowEdge("e3", "cond", "log", "no", label="no"),
)
STEP_SECONDS = 0.6
PALETTE = (
    ("trigger", "Schedule", "clock"),
    ("action", "Call API", "globe"),
    FlowNode("template", "Send email", 0, 0, "action", "mail", "Notifies whoever needs to know"),
    FlowNode("template", "Has error?", 0, 0, "condition", None, "Branches the flow", outputs=("yes", "no")),
    ("output", "End", "flag"),
)


class FlowState(State):
    nodes: tuple[FlowNode, ...] = NODES
    edges: tuple[FlowEdge, ...] = EDGES
    selected: str | None = None
    running: bool = False
    last: str = "Drag a node, pull from an output port to an input one, or press Delete."

    def change(self, change: FlowChange) -> None:
        self.nodes, self.edges = change.nodes, change.edges
        self.last = f"{len(change.nodes)} nodes and {len(change.edges)} wires"

    def select(self, node_id: str | None) -> None:
        self.selected = node_id

    def tidy(self) -> None:
        self.nodes = auto_layout(self.nodes, self.edges)

    def _status(self, node_id: str, status: str | None) -> None:
        self.nodes = tuple(replace(n, status=status) if n.id == node_id else n for n in self.nodes)

    async def run_all(self) -> None:
        self.running = True
        self.nodes = tuple(replace(n, status=None) for n in self.nodes)
        for node in sorted(self.nodes, key=lambda n: (n.x, n.y)):
            self._status(node.id, "running")
            await asyncio.sleep(STEP_SECONDS)
            self._status(node.id, "success")
        self.running = False
        toast("Flow ran", tone="success")

    async def run_one(self, node_id: str) -> None:
        self._status(node_id, "running")
        await asyncio.sleep(STEP_SECONDS)
        self._status(node_id, "success")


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
