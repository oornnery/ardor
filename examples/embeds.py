"""Diagrama mermaid e mapa Leaflet: libs embutidas no pacote, carregadas só quando aparecem.

    uv run python examples/embeds.py [--web]
    uv run python examples/embeds.py --screenshot embeds.png --size 1100x800

O mapa precisa de rede para os tiles do OpenStreetMap; sem ela ficam os controles e os marcadores.
"""

from ardor import (
    App,
    Card,
    Column,
    Grid,
    Header,
    Heading,
    Map,
    Markdown,
    Marker,
    Mermaid,
    Spacer,
    State,
    Text,
    ThemeToggle,
)

FLOW = """graph LR
  A[Evento] --> B{Handler}
  B -->|muda estado| C[Diff]
  B -->|nada mudou| D[Fim]
  C --> E[Patch no WebView]
"""
DOC = """Um bloco `mermaid` no Markdown vira diagrama:

```mermaid
sequenceDiagram
  Python->>WebView: patch
  WebView-->>Python: clique
```
"""
PLACES = [Marker(-23.5614, -46.6559, "Avenida Paulista"), Marker(-23.5874, -46.6576, "Parque Ibirapuera")]


class Demo(State):
    picked: str = "Clique no mapa"
    marker: str = "Nenhum marcador"

    def pick(self, point: tuple[float, float]) -> None:
        self.picked = f"{point[0]:.4f}, {point[1]:.4f}"

    def pick_marker(self, marker: Marker) -> None:
        self.marker = marker.label


def view(s: Demo):
    with Header("Embeds"):
        yield Spacer()
        yield ThemeToggle()
    with Column(gap=6, pad=6, grow=True, css={"overflow_y": "auto"}):
        yield Heading("Diagrama e mapa", level=2)
        with Grid(cols=2, gap=6):
            with Card(title="Fluxo de um evento", key="flow"):
                yield Mermaid(FLOW, label="Fluxo de um evento")
            with Card(title="Markdown", key="doc"):
                yield Markdown(DOC)
        with Card(title="São Paulo", description=f"{s.picked} · {s.marker}", key="map"):
            yield Map(
                center=(-23.5744, -46.6567),
                zoom=13,
                markers=PLACES,
                height="22rem",
                label="Mapa de São Paulo",
                on_click=Demo.pick,
                on_marker=Demo.pick_marker,
            )
            yield Text("Dados do mapa: OpenStreetMap.", muted=True)


if __name__ == "__main__":
    App(Demo(), view, title="Embeds").run()
