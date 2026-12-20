"""Mermaid diagram and Leaflet map: libraries bundled in the package, loaded only when they appear.

    uv run python examples/embeds.py [--web]
    uv run python examples/embeds.py --screenshot embeds.png --size 1100x800

The map needs a network connection for the OpenStreetMap tiles; without it the controls and markers still show.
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

FLOW = """graph TD
  A[Event] --> B{Handler}
  B -->|state changed| C[Diff]
  B -->|nothing changed| D[End]
  C --> E[Patch to WebView]
"""
DOC = """A `mermaid` block in Markdown becomes a diagram:

```mermaid
sequenceDiagram
  Python->>WebView: patch
  WebView-->>Python: click
```
"""
PLACES = [Marker(-23.5614, -46.6559, "Paulista Avenue"), Marker(-23.5874, -46.6576, "Ibirapuera Park")]


class Demo(State):
    picked: str = "Click on the map"
    marker: str = "No marker"

    def pick(self, point: tuple[float, float]) -> None:
        self.picked = f"{point[0]:.4f}, {point[1]:.4f}"

    def pick_marker(self, marker: Marker) -> None:
        self.marker = marker.label


def view(s: Demo):
    with Header("Embeds"):
        yield Spacer()
        yield ThemeToggle()
    with Column(gap=6, pad=6, grow=True, css={"overflow_y": "auto"}):
        yield Heading("Diagram and map", level=2)
        with Grid(cols=2, gap=6):
            with Card(title="Event flow", key="flow"):
                yield Mermaid(FLOW, label="Event flow")
            with Card(title="Markdown", key="doc"):
                yield Markdown(DOC)
        with Card(title="São Paulo", description=f"{s.picked} · {s.marker}", key="map"):
            yield Map(
                center=(-23.5744, -46.6567),
                zoom=13,
                markers=PLACES,
                height="22rem",
                label="Map of São Paulo",
                on_click=Demo.pick,
                on_marker=Demo.pick_marker,
            )
            yield Text("Map data: OpenStreetMap.", muted=True)


if __name__ == "__main__":
    App(Demo(), view, title="Embeds").run()
