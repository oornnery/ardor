"""Graph: grafo interativo de notas ligadas, com simulação de forças e canvas (no estilo do grafo de um app de notas).

Os dados chegam validados no Python (ids únicos, arestas entre ids que existem, limites); a simulação e o
desenho ficam no JS. Escolher um nó chama `on_select(state, id)`.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from ..tree import Node

type Handler = Callable[..., Any]

MAX_NODES = 5000
MAX_EDGES = 20_000
MAX_ID = 64  # caracteres de um id ou de um grupo
MAX_LABEL = 200
MIN_SIZE, MAX_SIZE = 0.25, 8.0


@dataclass(frozen=True, slots=True)
class GraphNode:
    """Nó do `Graph`: `id` único, `label` (o texto que se vê), `group` (decide a cor) e `size` (1 = normal)."""

    id: str
    label: str
    group: str = ""
    size: float = 1.0

    def __post_init__(self) -> None:
        for what, value, limit in (("id", self.id, MAX_ID), ("label", self.label, MAX_LABEL)):
            if not isinstance(value, str) or not 0 < len(value) <= limit:
                raise ValueError(f"{what} de nó inválido: use um texto de 1 a {limit} caracteres")
        if not isinstance(self.group, str) or len(self.group) > MAX_ID:
            raise ValueError(f"group inválido: use um texto de até {MAX_ID} caracteres")
        size = self.size
        if isinstance(size, bool) or not isinstance(size, (int, float)) or not math.isfinite(size):
            raise ValueError("size precisa ser um número finito")
        if not MIN_SIZE <= size <= MAX_SIZE:
            raise ValueError(f"size fora de {MIN_SIZE}..{MAX_SIZE}")


def _check_graph(nodes: tuple[GraphNode, ...], edges: tuple[Any, ...]) -> tuple[dict[str, int], list[list[int]]]:
    if len(nodes) > MAX_NODES or len(edges) > MAX_EDGES:
        raise ValueError(f"o grafo tem no máximo {MAX_NODES} nós e {MAX_EDGES} arestas")
    index = {n.id: i for i, n in enumerate(nodes)}
    if len(index) != len(nodes):
        raise ValueError("ids de nó repetidos")
    links, seen = [], set()
    for edge in edges:
        if not isinstance(edge, (tuple, list)) or len(edge) != 2 or not all(isinstance(e, str) for e in edge):
            raise ValueError("cada aresta é um par (id, id)")
        a, b = edge
        if a not in index or b not in index:
            raise ValueError(f"aresta {(a, b)!r} liga um id que não existe")
        if a == b:
            raise ValueError(f"aresta {(a, b)!r} liga o nó a si mesmo")
        if (key := frozenset(edge)) in seen:
            raise ValueError(f"aresta {(a, b)!r} repetida")
        seen.add(key)
        links.append([index[a], index[b]])
    return index, links


class Graph(Node):
    """Grafo de notas ligadas: os nós se repelem, as arestas puxam e a simulação para sozinha quando esfria.

    `Graph(nodes, edges, on_select=Notes.pick, selected=s.note)`; `edges` são pares de ids `("a", "b")`.
    `on_select(state, id)` recebe o id do nó clicado (ou Enter na lista); `selected` destaca um nó vindo do estado.
    Passar o ponteiro acende o nó e os vizinhos; arrastar um nó o prende enquanto segura; arrastar o fundo anda,
    a roda dá zoom no cursor e duplo clique no fundo ajusta à tela. `labels=False` esconde os rótulos (o nó sob o
    ponteiro e o escolhido continuam com rótulo). Para leitor de tela e teclado há uma lista escondida dos nós
    (`role="listbox"`, "N ligações"): setas andam, Enter escolhe.
    """

    kind = "graph"

    def __init__(
        self,
        nodes: Iterable[GraphNode],
        edges: Iterable[tuple[str, str]] = (),
        *,
        on_select: Handler | None = None,
        selected: str | None = None,
        labels: bool = True,
        height: int | str = 100,
        label: str | None = None,
        **props: Any,
    ) -> None:
        items, links = tuple(nodes), tuple(edges)
        index, pairs = _check_graph(items, links)
        if selected is not None and selected not in index:
            raise ValueError(f"selected {selected!r} não é um nó do grafo")
        data = [{"id": n.id, "label": n.label, "group": n.group, "size": n.size} for n in items]
        super().__init__(nodes=data, links=pairs, selected=selected, labels=labels, label=label, height=height, **props)
        self.on("select", on_select, clean=lambda d: d if isinstance(d, str) and d in index else _unknown())


def _unknown() -> str:
    raise ValueError("nó desconhecido")
