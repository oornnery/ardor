"""Graph: an interactive graph of linked notes."""

from __future__ import annotations

from ardor import Badge, Button, Graph, GraphNode, Row, State, Text

from ..kit import Dice, demo, page
from ..registry import docs

TOPICS = ("Ideas", "Projects", "Reading", "People")
BIG = 500


def make_notes(count: int, seed: int) -> tuple[tuple[GraphNode, ...], tuple[tuple[str, str], ...]]:
    """Notes in groups: each links to an earlier one in its group and, sometimes, to one outside."""
    rng = Dice(seed)
    nodes, edges = [], []
    for i in range(count):
        group = TOPICS[i % len(TOPICS)]
        nodes.append(GraphNode(f"n{i}", f"{group} {i // len(TOPICS) + 1}", group, 1 + (i % 7 == 0)))
        if i >= len(TOPICS):
            edges.append((f"n{i}", f"n{i - len(TOPICS) * rng.randint(1, max(1, i // len(TOPICS)))}"))
        if i > 8 and rng.random() < 0.15:
            edges.append((f"n{i}", f"n{rng.randrange(i)}"))
    unique = {frozenset(e): e for e in edges if e[0] != e[1]}  # no loops or repeated edges
    return tuple(nodes), tuple(unique.values())


SMALL = make_notes(40, 1)
LARGE = make_notes(BIG, 2)


class GraphState(State):
    picked: str | None = None
    big: bool = False

    def pick(self, node_id: str) -> None:
        self.picked = node_id

    def toggle_big(self) -> None:
        self.big = not self.big
        self.picked = None


def graph_basic(s):
    nodes, edges = LARGE if s.graph.big else SMALL
    names = {n.id: n.label for n in nodes}
    yield Row(
        Button(f"{BIG} notes" if not s.graph.big else "40 notes", variant="outline", on_click=GraphState.toggle_big),
        Badge(names.get(s.graph.picked, "No note chosen"), tone="secondary"),
        Text(f"{len(nodes)} notes, {len(edges)} links", muted=True, size="sm"),
        gap=2,
        align="center",
    )
    yield Graph(nodes, edges, on_select=GraphState.pick, selected=s.graph.picked, height=110, key="notes-graph")


def graph_plain(s):
    nodes, edges = SMALL
    small = nodes[:12]
    ids = {n.id for n in small}
    yield Graph(small, tuple(e for e in edges if set(e) <= ids), labels=False, height=70)


@docs("flow", "Graph")
def graph(s):
    yield page(
        "Graph",
        "A graph of linked notes, in the style of a notes app graph: nodes repel each other, links pull and the "
        "simulation stops by itself when it cools. Drawn on a canvas, with the theme colors.",
        demo(
            graph_basic,
            "Notes",
            "Hover: the node and its neighbors light up. Drag a node (it stays pinned while held), drag the "
            "background to pan, use the wheel to zoom and double-click the background to fit the screen. Tab reaches "
            "the hidden node list: arrows move and Enter picks. The button switches to 500 notes.",
        ),
        demo(
            graph_plain,
            "No labels",
            "With `labels=False` only the node under the pointer and the chosen one have a label.",
        ),
        props={
            "nodes": "Tuple of `GraphNode(id, label, group, size)`; `group` sets the color.",
            "edges": "Pairs of ids `(a, b)`; only between existing nodes.",
            "on_select": "Handler `(state, id)` for the clicked node (or Enter in the list).",
            "selected": "Id of the highlighted node, from the state.",
            "labels": "`False` hides the labels (the node under the pointer and the chosen one stay).",
            "height": "Height (spacing scale or CSS).",
        },
        also=("GraphNode",),
    )
