"""FlowEditor: editor de fluxo de nós ligados por cabos (automação visual).

Os nós e os cabos ficam no estado da app. Cada mudança da página (mover, ligar, apagar, desfazer) chega ao
Python como um `FlowChange` já validado, com a mesma regra do JS (sem ligar nó a si mesmo, sem duplicata, sem
ciclo); o handler grava `change.nodes` e `change.edges`. O JS só desenha e navega.
"""

from __future__ import annotations

import dataclasses
import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from ..icons import icon_svg
from ..tree import Node

type Handler = Callable[..., Any]
type FlowKind = Literal["trigger", "action", "condition", "output"]
type FlowStatus = Literal["running", "success", "error"]

FLOW_KINDS = ("trigger", "action", "condition", "output")
FLOW_STATUS = ("running", "success", "error")
KIND_ICONS = {"trigger": "zap", "action": "settings", "condition": "git-branch", "output": "flag"}
MAX_NODES = 500
MAX_EDGES = 2000
MAX_ID = 64  # caracteres de um id (de nó, de cabo ou de porta)
MAX_TEXT = 200  # caracteres de um título, descrição ou rótulo
MAX_PORTS = 8
MAX_PALETTE = 32  # modelos do menu "Adicionar"
MAX_COORD = 100_000  # px do mundo, para os dois lados
LAYER_GAP = (280, 140)  # px entre colunas e entre linhas do `auto_layout`


def _text(value: Any, what: str, limit: int, *, empty: bool = False) -> str:
    if not isinstance(value, str) or len(value) > limit or not (value or empty):
        raise ValueError(f"{what} inválido: use um texto de {'0' if empty else '1'} a {limit} caracteres")
    return value


def _coord(value: Any, what: str) -> float:
    try:
        finite = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    except OverflowError:  # int grande demais para float
        finite = False
    if not finite:
        raise ValueError(f"{what} precisa ser um número finito")
    if abs(value) > MAX_COORD:
        raise ValueError(f"{what} fora de -{MAX_COORD}..{MAX_COORD}")
    return value


def _ports(value: Any, what: str) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)) or len(value) > MAX_PORTS:
        raise ValueError(f"{what}: uma lista de até {MAX_PORTS} portas")
    for port in value:
        _text(port, "nome de porta", MAX_ID)
    if len(set(value)) != len(value):
        raise ValueError(f"{what}: portas repetidas")
    return tuple(value)


@dataclass(frozen=True, slots=True)
class FlowNode:
    """Nó do `FlowEditor`. `id` é único; `x` e `y` são a posição no mundo (px).

    `kind` (`trigger`, `action`, `condition`, `output`) dá a cor de destaque; `icon` é um nome do Lucide (o
    padrão vem do `kind`). `inputs` e `outputs` nomeiam as portas (até 8 de cada). `status` (`running`,
    `success`, `error` ou `None`) põe o anel e o ícone de estado.
    """

    id: str
    title: str
    x: float
    y: float
    kind: FlowKind = "action"
    icon: str | None = None
    description: str = ""
    inputs: tuple[str, ...] = ("in",)
    outputs: tuple[str, ...] = ("out",)
    status: FlowStatus | None = None

    def __post_init__(self) -> None:
        _text(self.id, "id de nó", MAX_ID)
        _text(self.title, "título de nó", MAX_TEXT)
        _text(self.description, "descrição de nó", MAX_TEXT, empty=True)
        _coord(self.x, "x")
        _coord(self.y, "y")
        if self.kind not in FLOW_KINDS:
            raise ValueError(f"kind {self.kind!r} desconhecido; use {', '.join(FLOW_KINDS)}")
        if self.status is not None and self.status not in FLOW_STATUS:
            raise ValueError(f"status {self.status!r} desconhecido; use {', '.join(FLOW_STATUS)} ou None")
        object.__setattr__(self, "inputs", _ports(self.inputs, "inputs"))
        object.__setattr__(self, "outputs", _ports(self.outputs, "outputs"))
        icon_svg(self.icon or KIND_ICONS[self.kind])  # nome desconhecido levanta KeyError com sugestões

    def to_json(self) -> dict[str, Any]:
        name = self.icon or KIND_ICONS[self.kind]
        out: dict[str, Any] = {
            "id": self.id,
            "title": self.title,
            "x": self.x,
            "y": self.y,
            "kind": self.kind,
            "icon": icon_svg(name),
            "icon_name": name,
            "description": self.description,
            "inputs": list(self.inputs),
            "outputs": list(self.outputs),
        }
        if self.status:
            out["status"] = self.status
        return out


@dataclass(frozen=True, slots=True)
class FlowEdge:
    """Cabo do `FlowEditor`: da porta `source_port` do nó `source` à porta `target_port` do nó `target`."""

    id: str
    source: str
    target: str
    source_port: str = "out"
    target_port: str = "in"
    label: str = ""

    def __post_init__(self) -> None:
        for what, value in (("id", self.id), ("source", self.source), ("target", self.target)):
            _text(value, f"{what} de cabo", MAX_ID)
        _text(self.source_port, "porta", MAX_ID)
        _text(self.target_port, "porta", MAX_ID)
        _text(self.label, "rótulo de cabo", MAX_TEXT, empty=True)

    def to_json(self) -> dict[str, str]:
        return dataclasses.asdict(self)


@dataclass(frozen=True, slots=True)
class FlowChange:
    """O que `on_change` recebe: todos os nós e cabos como ficaram na página, já validados."""

    nodes: tuple[FlowNode, ...]
    edges: tuple[FlowEdge, ...]


def link_error(nodes: dict[str, FlowNode], edges: Iterable[FlowEdge], new: FlowEdge) -> str | None:
    """Por que `new` não pode entrar em `edges` (ou `None` se pode). A mesma regra roda no JS."""
    source, target = nodes.get(new.source), nodes.get(new.target)
    if source is None or target is None:
        return "o cabo liga um nó que não existe"
    if new.source_port not in source.outputs or new.target_port not in target.inputs:
        return "porta inexistente"
    if new.source == new.target:
        return "um nó não liga a si mesmo"
    key = (new.source, new.source_port, new.target, new.target_port)
    follow: dict[str, list[str]] = {}
    for e in edges:
        if (e.source, e.source_port, e.target, e.target_port) == key:
            return "essa ligação já existe"
        follow.setdefault(e.source, []).append(e.target)
    seen, todo = set(), [new.target]
    while todo:  # o destino já alcança a origem? então fecharia um ciclo
        here = todo.pop()
        if here == new.source:
            return "essa ligação fecharia um ciclo"
        if here not in seen:
            seen.add(here)
            todo.extend(follow.get(here, ()))
    return None


def _check_flow(nodes: Sequence[FlowNode], edges: Sequence[FlowEdge]) -> dict[str, FlowNode]:
    if len(nodes) > MAX_NODES or len(edges) > MAX_EDGES:
        raise ValueError(f"o fluxo tem no máximo {MAX_NODES} nós e {MAX_EDGES} cabos")
    by_id = {n.id: n for n in nodes}
    if len(by_id) != len(nodes) or len({e.id for e in edges}) != len(edges):
        raise ValueError("ids de nó e de cabo precisam ser únicos")
    kept: list[FlowEdge] = []
    for edge in edges:
        if (why := link_error(by_id, kept, edge)) is not None:
            raise ValueError(f"cabo {edge.id!r}: {why}")
        kept.append(edge)
    return by_id


def auto_layout(nodes: Iterable[FlowNode], edges: Iterable[FlowEdge]) -> tuple[FlowNode, ...]:
    """Os nós em camadas da esquerda para a direita (ordem topológica); cada nó fica uma camada depois do mais
    fundo dos seus antecessores. Não mexe nos originais."""
    items, links = tuple(nodes), tuple(edges)
    by_id = _check_flow(items, links)
    layer = dict.fromkeys(by_id, 0)
    for _ in by_id:  # relaxa as arestas; sem ciclo, para em no máximo len(nós) passadas
        moved = False
        for e in links:
            if layer[e.target] < layer[e.source] + 1:
                layer[e.target] = layer[e.source] + 1
                moved = True
        if not moved:
            break
    rows: dict[int, int] = {}
    out = []
    for n in items:
        row = rows[layer[n.id]] = rows.get(layer[n.id], -1) + 1
        out.append(dataclasses.replace(n, x=layer[n.id] * LAYER_GAP[0], y=row * LAYER_GAP[1]))
    return tuple(out)


def _clean_ref(item: Any, known: dict[str, FlowNode]) -> FlowNode:
    """`[id, x, y]` de um nó que o Python conhece, ou `[id, x, y, dados]` de um que a página restaurou."""
    if not isinstance(item, (list, tuple)) or len(item) not in (3, 4) or not isinstance(item[0], str):
        raise ValueError("nó inválido")
    nid, x, y, *rest = item
    x, y = _coord(x, "x"), _coord(y, "y")
    if nid in known:
        node = dataclasses.replace(known[nid], x=x, y=y)
        if not rest:
            return node
        if not isinstance(rest[0], dict) or rest[0].keys() != {"title"}:  # renomear: o único campo que a página muda
            raise ValueError("nó inválido")
        return dataclasses.replace(node, title=rest[0]["title"])
    keys = {"title", "kind", "icon_name", "description", "inputs", "outputs"}
    if not rest or not isinstance(rest[0], dict) or not rest[0].keys() <= keys:
        raise ValueError("nó desconhecido")
    fields: dict[str, Any] = {("icon" if k == "icon_name" else k): v for k, v in rest[0].items()}
    try:
        return FlowNode(nid, fields.pop("title", ""), x, y, **fields)
    except (KeyError, TypeError) as exc:  # ícone que não existe, tipo errado: tudo vira ValueError
        raise ValueError(f"nó inválido: {exc}") from None


def _palette_item(item: Any) -> dict[str, Any]:
    """Um modelo do menu "Adicionar": um `FlowNode` (id, x e y não contam) ou `(kind, title, icon)`."""
    if isinstance(item, FlowNode):
        node = item
    elif isinstance(item, tuple) and len(item) == 3:
        kind, title, icon = item
        inputs = () if kind == "trigger" else ("in",)
        outputs = () if kind == "output" else ("out",)
        node = FlowNode("modelo", title, 0, 0, kind, icon, inputs=inputs, outputs=outputs)
    else:
        raise ValueError("palette: use `FlowNode` ou `(kind, title, icon)`")
    return {k: v for k, v in node.to_json().items() if k not in ("id", "x", "y", "status")}


def _clean_change(data: Any, known: dict[str, FlowNode], old: dict[str, FlowEdge]) -> FlowChange:
    if not isinstance(data, dict) or data.keys() != {"nodes", "edges"}:
        raise ValueError("mudança de fluxo inválida")
    raw_nodes, raw_edges = data["nodes"], data["edges"]
    if not isinstance(raw_nodes, list) or not isinstance(raw_edges, list):
        raise ValueError("mudança de fluxo inválida")
    nodes = tuple(_clean_ref(item, known) for item in raw_nodes)
    by_id = _check_flow(nodes, ())
    edges: list[FlowEdge] = []
    for item in raw_edges:
        if not isinstance(item, (list, tuple)) or len(item) != 6:
            raise ValueError("cabo inválido")
        edge = FlowEdge(*item)
        if edge.id in old and dataclasses.replace(old[edge.id], label=edge.label) != edge:
            raise ValueError("a página não troca as pontas de um cabo que já existe")
        if (why := link_error(by_id, edges, edge)) is not None:
            raise ValueError(why)
        edges.append(edge)
    if len(edges) > MAX_EDGES or len({e.id for e in edges}) != len(edges):
        raise ValueError("ids de cabo repetidos ou cabos demais")
    return FlowChange(nodes, tuple(edges))


class FlowEditor(Node):
    """Editor de fluxo: nós em cartões ligados por cabos curvos, com pan, zoom, minimapa e desfazer.

    `FlowEditor(s.nodes, s.edges, on_change=Flow.change, on_select=Flow.select, on_run=Flow.run)`

    `on_change(state, change)` recebe um `FlowChange` (`nodes`, `edges`) já validado; o handler grava os dois
    campos. `on_select(state, id)` recebe o id do nó quando um só está selecionado (ou `None`). `on_run(state, id)`
    liga o botão ▶ de cada nó. `palette` (tupla de `FlowNode` modelo, ou de `(kind, title, icon)`) acrescenta o
    menu "Adicionar" (e o duplo clique no fundo): o nó novo nasce com id gerado pela página e chega ao `on_change`
    já validado. Duplo clique no título de um nó ou num cabo renomeia o nó ou edita o rótulo. Se o handler recusa
    (`ValueError`) ou não grava, a página volta em ~600 ms ao que o Python tem. Com `readonly=True` ou sem
    `on_change` nada se edita (pan, zoom e seleção ficam).
    Arrastar o cabeçalho move o nó; puxar de uma porta de saída até uma de entrada liga (recusa a si mesmo,
    duplicata e ciclo); Delete apaga a seleção; Shift ou o retângulo seleciona vários; Ctrl+roda dá zoom; Ctrl+Z
    desfaz. Teclado: Tab percorre os nós, setas movem, Enter seleciona, `C` liga (Tab escolhe o destino).
    """

    kind = "flow"

    def __init__(
        self,
        nodes: Iterable[FlowNode],
        edges: Iterable[FlowEdge] = (),
        *,
        on_change: Handler | None = None,
        on_select: Handler | None = None,
        on_run: Handler | None = None,
        palette: Sequence[FlowNode | tuple[str, str, str]] = (),
        readonly: bool = False,
        height: int | str = 120,
        label: str | None = None,
        **props: Any,
    ) -> None:
        items, links = tuple(nodes), tuple(edges)
        known = _check_flow(items, links)
        old = {e.id: e for e in links}
        models = [_palette_item(item) for item in palette]
        if len(models) > MAX_PALETTE:
            raise ValueError(f"a palette tem no máximo {MAX_PALETTE} modelos")
        icons = {name: icon_svg(name) for name in ("play", "plus", "minus", "maximize", "loader-circle")}
        super().__init__(
            nodes=[n.to_json() for n in items],
            edges=[e.to_json() for e in links],
            editable=True if on_change and not readonly else None,
            runnable=True if on_run else None,
            palette=models or None,
            icons=icons,
            label=label,
            height=height,
            **props,
        )
        self.on("change", on_change, clean=lambda d: _clean_change(d, known, old))
        self.on("select", on_select, clean=lambda d: _clean_select(d, known))
        self.on("run", on_run, clean=lambda d: _clean_select(d, known, required=True))


def _clean_select(data: Any, known: dict[str, FlowNode], *, required: bool = False) -> str | None:
    if data is None and not required:
        return None
    if not isinstance(data, str) or data not in known:
        raise ValueError("nó desconhecido")
    return data
