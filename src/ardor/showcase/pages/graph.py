"""Graph: grafo interativo de notas ligadas."""

from __future__ import annotations

from ardor import Badge, Button, Graph, GraphNode, Row, State, Text

from ..kit import Dice, demo, page
from ..registry import docs

TOPICS = ("Ideias", "Projetos", "Leituras", "Pessoas")
BIG = 500


def make_notes(count: int, seed: int) -> tuple[tuple[GraphNode, ...], tuple[tuple[str, str], ...]]:
    """Notas em grupos: cada uma liga a uma anterior do mesmo grupo e, às vezes, a uma de fora."""
    rng = Dice(seed)
    nodes, edges = [], []
    for i in range(count):
        group = TOPICS[i % len(TOPICS)]
        nodes.append(GraphNode(f"n{i}", f"{group} {i // len(TOPICS) + 1}", group, 1 + (i % 7 == 0)))
        if i >= len(TOPICS):
            edges.append((f"n{i}", f"n{i - len(TOPICS) * rng.randint(1, max(1, i // len(TOPICS)))}"))
        if i > 8 and rng.random() < 0.15:
            edges.append((f"n{i}", f"n{rng.randrange(i)}"))
    unique = {frozenset(e): e for e in edges if e[0] != e[1]}  # sem laço nem aresta repetida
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
        Button(f"{BIG} notas" if not s.graph.big else "40 notas", variant="outline", on_click=GraphState.toggle_big),
        Badge(names.get(s.graph.picked, "Nenhuma nota escolhida"), tone="secondary"),
        Text(f"{len(nodes)} notas, {len(edges)} ligações", muted=True, size="sm"),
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
        "Grafo de notas ligadas, no estilo do grafo de um app de notas: os nós se repelem, as ligações puxam e a "
        "simulação para sozinha quando esfria. Desenhado em canvas, com as cores do tema.",
        demo(
            graph_basic,
            "Notas",
            "Passe o ponteiro: o nó e os vizinhos acendem. Arraste um nó (ele fica preso enquanto segura), arraste o "
            "fundo para andar, use a roda para o zoom e dê duplo clique no fundo para ajustar à tela. Tab chega à "
            "lista escondida de nós: setas andam e Enter escolhe. O botão troca por 500 notas.",
        ),
        demo(graph_plain, "Sem rótulos", "Com `labels=False` só o nó sob o ponteiro e o escolhido têm rótulo."),
        props={
            "nodes": "Tupla de `GraphNode(id, label, group, size)`; `group` dá a cor.",
            "edges": "Pares de ids `(a, b)`; só entre nós que existem.",
            "on_select": "Handler `(state, id)` do nó clicado (ou Enter na lista).",
            "selected": "Id do nó destacado, vindo do estado.",
            "labels": "`False` esconde os rótulos (o nó sob o ponteiro e o escolhido ficam).",
            "height": "Altura (escala de espaçamento ou CSS).",
        },
        also=("GraphNode",),
    )
