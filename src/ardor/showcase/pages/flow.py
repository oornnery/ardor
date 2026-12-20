"""FlowEditor: editor de fluxo de nós ligados por cabos."""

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
    FlowNode("hook", "Webhook recebido", 0, 40, "trigger", "globe", "POST /pedidos"),
    FlowNode(
        "cond", "Valor acima de 100?", 280, 40, "condition", None, "Pedido grande ou pequeno", outputs=("sim", "não")
    ),
    FlowNode("mail", "Enviar e-mail", 560, -40, "action", "mail", "Avisa o time de vendas"),
    FlowNode("log", "Registrar no log", 560, 140, "action", "database", "Guarda o pedido"),
)
EDGES = (
    FlowEdge("e1", "hook", "cond"),
    FlowEdge("e2", "cond", "mail", "sim", label="sim"),
    FlowEdge("e3", "cond", "log", "não", label="não"),
)
STEP_SECONDS = 0.6
PALETTE = (
    ("trigger", "Agendamento", "clock"),
    ("action", "Chamar API", "globe"),
    FlowNode("modelo", "Enviar e-mail", 0, 0, "action", "mail", "Avisa quem precisa saber"),
    FlowNode("modelo", "Tem erro?", 0, 0, "condition", None, "Desvia o fluxo", outputs=("sim", "não")),
    ("output", "Fim", "flag"),
)


class FlowState(State):
    nodes: tuple[FlowNode, ...] = NODES
    edges: tuple[FlowEdge, ...] = EDGES
    selected: str | None = None
    running: bool = False
    last: str = "Arraste um nó, puxe de uma porta de saída até uma de entrada, ou aperte Delete."

    def change(self, change: FlowChange) -> None:
        self.nodes, self.edges = change.nodes, change.edges
        self.last = f"{len(change.nodes)} nós e {len(change.edges)} cabos"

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
        toast("Fluxo executado", tone="success")

    async def run_one(self, node_id: str) -> None:
        self._status(node_id, "running")
        await asyncio.sleep(STEP_SECONDS)
        self._status(node_id, "success")


def flow_basic(s):
    with Row(gap=2):
        yield Button("Executar", on_click=FlowState.run_all, disabled=s.flow.running)
        yield Button("Organizar", variant="outline", on_click=FlowState.tidy)
    yield FlowEditor(
        s.flow.nodes,
        s.flow.edges,
        on_change=FlowState.change,
        on_select=FlowState.select,
        on_run=FlowState.run_one,
        palette=PALETTE,
        label="Fluxo de automação",
        height=100,
        key="flow-demo",
    )
    with Card(pad=4, gap=1, width="100%", key="flow-panel"):
        yield from flow_panel(s)
    yield Text(s.flow.last, muted=True, size="sm")


def flow_panel(s):
    node = next((n for n in s.flow.nodes if n.id == s.flow.selected), None)
    if node is None:
        yield Text("Selecione um nó.", muted=True, size="sm")
        return
    with Row(gap=2, align="center"):
        yield Text(node.title, weight="semibold")
        yield Badge(node.kind, tone="secondary")
    yield Text(node.description or "Sem descrição.", muted=True, size="sm")
    ports = f"Entradas: {', '.join(node.inputs) or 'nenhuma'} · saídas: {', '.join(node.outputs) or 'nenhuma'}"
    yield Text(f"{ports} · estado: {node.status or 'parado'}", size="sm")


def flow_readonly(s):
    yield FlowEditor(NODES, EDGES, readonly=True, height=70, label="Fluxo só de leitura")


@docs("flow", "FlowEditor")
def flow_editor(s):
    yield page(
        "FlowEditor",
        "Editor de fluxo de nós ligados por cabos, no estilo das ferramentas de automação visual. Arraste os nós, "
        "ligue as portas, dê zoom e ande pela tela; o Python recebe cada mudança já validada.",
        demo(
            flow_basic,
            "Automação",
            "Arraste o cabeçalho de um nó; puxe de uma porta de saída até uma de entrada para ligar (recusa ligar a si "
            "mesmo, repetir e fechar ciclo); clique num cabo e aperte Delete; Shift ou o retângulo (Shift e arrastar o "
            'fundo) escolhem vários; Ctrl+roda dá zoom; Ctrl+Z desfaz. "Adicionar" (ou duplo clique '
            "no fundo) cria um nó; "
            "duplo clique no título renomeia e no cabo edita o rótulo (F2 no teclado). Teclado: Tab entre nós, setas "
            "movem, C liga.",
        ),
        demo(flow_readonly, "Só de leitura", "Com `readonly=True` a tela só anda, dá zoom e seleciona."),
        props={
            "nodes": "Tupla de `FlowNode(id, title, x, y, kind, icon, description, inputs, outputs, status)`.",
            "edges": "Tupla de `FlowEdge(id, source, target, source_port, target_port, label)`.",
            "on_change": "Handler `(state, change)`: um `FlowChange(nodes, edges)` já validado; grave os dois campos.",
            "on_select": "Handler `(state, id)` com o nó escolhido (ou `None` se nenhum ou vários).",
            "palette": 'Modelos do menu "Adicionar": `FlowNode` (id e posição não contam) ou `(kind, title, icon)`.',
            "on_run": "Handler `(state, id)` do botão ▶ de cada nó; sem ele o botão não aparece.",
            "readonly": "`True` deixa o fluxo só para ver.",
            "height": "Altura da tela (escala de espaçamento ou CSS).",
            "label": "Nome do editor para leitores de tela.",
        },
        also=("FlowNode", "FlowEdge", "FlowChange", "auto_layout"),
    )
