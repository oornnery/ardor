"""The flow group state: what its demos change."""

from __future__ import annotations

import asyncio
from dataclasses import replace

from ardor import FlowChange, FlowEdge, FlowNode, FlowStep, State, auto_layout, toast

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


RECIPE = (
    FlowStep("open", "Open the orders page", "open", "globe"),
    FlowStep(
        "each",
        "Repeat for each order",
        "repeat",
        steps=(
            FlowStep("read", "Read the total", "read", "scan-text"),
            FlowStep(
                "large",
                "If the total is over 100",
                "if",
                steps=(FlowStep("mail", "Email the sales team", "mail", "mail"),),
                otherwise=(FlowStep("log", "Write to the log", "log", "database"),),
            ),
        ),
    ),
    FlowStep("done", "Close the page", "close", "flag"),
)


def outline(steps: tuple[FlowStep, ...], prefix: str = "") -> list[str]:
    """The flow as numbered lines, the way an app would walk it to run it."""
    lines = []
    for n, step in enumerate(steps, 1):
        lines += [f"{prefix}{n} {step.title}", *outline(step.steps or (), f"{prefix}{n}.")]
        lines += outline(step.otherwise or (), f"{prefix}{n}.else.")
    return lines


class StepsState(State):
    steps: tuple[FlowStep, ...] = RECIPE

    def change(self, steps: tuple[FlowStep, ...]) -> None:
        self.steps = steps


class GraphState(State):
    picked: str | None = None
    big: bool = False

    def pick(self, node_id: str) -> None:
        self.picked = node_id

    def toggle_big(self) -> None:
        self.big = not self.big
        self.picked = None
