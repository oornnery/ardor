"""Externos: Mermaid e Map, com libs JS que vão no pacote e só carregam quando aparecem."""

from __future__ import annotations

from ardor import Button, Field, Map, Marker, Mermaid, Row, Select, State, Text, TextArea, toast

from ..kit import demo, page
from ..registry import docs

FLOW = """graph LR
    A[Pedido] --> B{Estoque?}
    B -->|Sim| C[Separar]
    B -->|Não| D[Reabastecer]
    C --> E[Enviar]
    D --> C"""
SEQUENCE = """sequenceDiagram
    participant U as Usuário
    participant A as App
    participant B as Banco
    U->>A: Clica em Salvar
    A->>B: INSERT pedido
    B-->>A: ok
    A-->>U: Aviso de sucesso"""
STATES = """stateDiagram-v2
    [*] --> Rascunho
    Rascunho --> Revisão: enviar
    Revisão --> Publicado: aprovar
    Revisão --> Rascunho: pedir ajustes
    Publicado --> [*]"""
GANTT = """gantt
    title Lançamento
    dateFormat YYYY-MM-DD
    section Produto
    Protótipo : done, 2026-12-01, 7d
    Testes    : active, 2026-12-08, 8d
    section Divulgação
    Site      : 2026-12-12, 6d"""
DIAGRAMS = {"flow": FLOW, "sequence": SEQUENCE, "states": STATES, "gantt": GANTT}
DIAGRAM_OPTIONS = [("flow", "Fluxograma"), ("sequence", "Sequência"), ("states", "Estados"), ("gantt", "Gantt")]
SAMPLE = "graph TD\n    Python --> ardor\n    ardor --> Janela"

PAULISTA = (-23.5614, -46.6559)
SQUARE = (-23.5505, -46.6333)
STOPS = (Marker(-23.5614, -46.6559, "Avenida Paulista"), Marker(-23.5874, -46.6576, "Parque Ibirapuera"))
ZOOMS = [(11, "Cidade"), (13, "Bairro"), (16, "Rua")]


class EmbedsState(State):
    diagram: str = "flow"
    code: Field = Field(SAMPLE)
    zoom: int = 13
    stops: tuple[Marker, ...] = STOPS
    last: str = "Clique no mapa para marcar um ponto."

    def add_stop(self, point: tuple[float, float]) -> None:
        lat, lon = point
        self.stops = (*self.stops, Marker(lat, lon, f"Ponto {len(self.stops) + 1}"))
        self.last = f"Marcado em {lat:.4f}, {lon:.4f}"

    def open_stop(self, marker: Marker) -> None:
        self.last = f"Marcador: {marker.label or 'sem nome'}"
        toast(marker.label or "Marcador")

    def clear_stops(self) -> None:
        self.stops = ()
        self.last = "Sem pontos. Clique no mapa para marcar."


# ---------------------------------------------------------------- Mermaid


def mermaid_basic(s):
    yield Select(EmbedsState.diagram, DIAGRAM_OPTIONS, label="Tipo de diagrama")
    yield Mermaid(DIAGRAMS[s.embeds.diagram], label="Diagrama de exemplo")


def mermaid_live(s):
    yield TextArea(s.embeds.code, label="Código mermaid", rows=4, debounce=400)
    yield Mermaid(s.embeds.code.value, label="Diagrama escrito pela pessoa")


@docs("embeds", "Mermaid")
def mermaid(s):
    shown = (
        demo(
            mermaid_basic,
            "Padrão",
            "Fluxograma, sequência, estados, Gantt... Segue o tema claro e escuro.",
            width=48,
        ),
        demo(mermaid_live, "Edição ao vivo", "Sintaxe inválida mostra a mensagem no lugar do diagrama.", width=34),
    )
    yield page(
        "Mermaid",
        "Diagramas escritos em texto (o mermaid vai no pacote e só é carregado quando aparece).",
        *shown,
        props={
            "code": "O texto do diagrama, na sintaxe do mermaid.",
            "label": "Descrição para leitores de tela.",
        },
    )


# ---------------------------------------------------------------- Map


def map_basic(s):
    yield Map(center=PAULISTA, zoom=13, markers=STOPS, height="16rem", label="Mapa de São Paulo")


def map_clicks(s):
    yield Map(
        center=SQUARE,
        zoom=s.embeds.zoom,
        markers=s.embeds.stops,
        height="16rem",
        on_click=EmbedsState.add_stop,
        on_marker=EmbedsState.open_stop,
        label="Mapa para marcar pontos",
    )
    with Row(gap=3, align="end"):
        yield Select(EmbedsState.zoom, ZOOMS, label="Zoom")
        yield Button("Limpar", variant="outline", icon="eraser", on_click=EmbedsState.clear_stops)
    yield Text(s.embeds.last, muted=True, size="sm")


@docs("embeds", "Map")
def map_page(s):
    shown = (
        demo(map_basic, "Padrão", "Os tiles vêm do OpenStreetMap: precisam de internet.", width=34),
        demo(
            map_clicks,
            "Interativo",
            "`on_click` recebe `(lat, lon)` e `on_marker` o `Marker`. `zoom` e `markers` mudam sem recriar o mapa.",
            width=34,
        ),
    )
    yield page(
        "Map",
        "Mapa Leaflet com marcadores (o Leaflet vai no pacote e só é carregado quando aparece).",
        *shown,
        also=("Marker",),
        props={
            "center": "`(latitude, longitude)` do centro.",
            "zoom": "De 0 (mundo) a 19 (rua).",
            "markers": "Lista de `Marker(lat, lon, rótulo)` ou tuplas.",
            "height": "Altura do mapa: `20rem`, `300`...",
            "label": "Descrição para leitores de tela.",
            "on_click": "Handler que recebe `(lat, lon)` do ponto clicado.",
            "on_marker": "Handler que recebe o `Marker` clicado.",
        },
    )
