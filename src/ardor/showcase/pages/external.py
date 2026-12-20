"""External: Mermaid and Map, JS libs that ship in the package and load only when they appear."""

from __future__ import annotations

from ardor import Button, Field, Map, Marker, Mermaid, Row, Select, State, Text, TextArea, toast

from ..kit import demo, page
from ..registry import docs

FLOW = """graph LR
    A[Order] --> B{In stock?}
    B -->|Yes| C[Pick]
    B -->|No| D[Restock]
    C --> E[Ship]
    D --> C"""
SEQUENCE = """sequenceDiagram
    participant U as User
    participant A as App
    participant B as Database
    U->>A: Clicks Save
    A->>B: INSERT order
    B-->>A: ok
    A-->>U: Success notice"""
STATES = """stateDiagram-v2
    [*] --> Draft
    Draft --> Review: submit
    Review --> Published: approve
    Review --> Draft: request changes
    Published --> [*]"""
GANTT = """gantt
    title Launch
    dateFormat YYYY-MM-DD
    section Product
    Prototype : done, 2026-12-01, 7d
    Testing   : active, 2026-12-08, 8d
    section Marketing
    Website   : 2026-12-12, 6d"""
DIAGRAMS = {"flow": FLOW, "sequence": SEQUENCE, "states": STATES, "gantt": GANTT}
DIAGRAM_OPTIONS = [("flow", "Flowchart"), ("sequence", "Sequence"), ("states", "States"), ("gantt", "Gantt")]
SAMPLE = "graph TD\n    Python --> ardor\n    ardor --> Window"

TIMES_SQUARE = (40.7580, -73.9855)
MIDTOWN = (40.7484, -73.9857)
STOPS = (Marker(40.7580, -73.9855, "Times Square"), Marker(40.7829, -73.9654, "Central Park"))
ZOOMS = [(11, "City"), (13, "District"), (16, "Street")]


class EmbedsState(State):
    diagram: str = "flow"
    code: Field = Field(SAMPLE)
    zoom: int = 13
    stops: tuple[Marker, ...] = STOPS
    last: str = "Click the map to mark a point."

    def add_stop(self, point: tuple[float, float]) -> None:
        lat, lon = point
        self.stops = (*self.stops, Marker(lat, lon, f"Point {len(self.stops) + 1}"))
        self.last = f"Marked at {lat:.4f}, {lon:.4f}"

    def open_stop(self, marker: Marker) -> None:
        self.last = f"Marker: {marker.label or 'unnamed'}"
        toast(marker.label or "Marker")

    def clear_stops(self) -> None:
        self.stops = ()
        self.last = "No points. Click the map to mark one."


# ---------------------------------------------------------------- Mermaid


def mermaid_basic(s):
    yield Select(EmbedsState.diagram, DIAGRAM_OPTIONS, label="Diagram type")
    yield Mermaid(DIAGRAMS[s.embeds.diagram], label="Sample diagram")


def mermaid_live(s):
    yield TextArea(s.embeds.code, label="Mermaid code", rows=4, debounce=400)
    yield Mermaid(s.embeds.code.value, label="Diagram written by the user")


@docs("embeds", "Mermaid")
def mermaid(s):
    shown = (
        demo(
            mermaid_basic,
            "Default",
            "Flowchart, sequence, states, Gantt... Follows the light and dark theme.",
            width=48,
        ),
        demo(mermaid_live, "Live editing", "Invalid syntax shows the message in place of the diagram.", width=34),
    )
    yield page(
        "Mermaid",
        "Diagrams written as text (mermaid ships in the package and loads only when it appears).",
        *shown,
        props={
            "code": "The diagram text, in mermaid syntax.",
            "label": "Description for screen readers.",
        },
    )


# ---------------------------------------------------------------- Map


def map_basic(s):
    yield Map(center=TIMES_SQUARE, zoom=13, markers=STOPS, height="16rem", label="Map of New York")


def map_clicks(s):
    yield Map(
        center=MIDTOWN,
        zoom=s.embeds.zoom,
        markers=s.embeds.stops,
        height="16rem",
        on_click=EmbedsState.add_stop,
        on_marker=EmbedsState.open_stop,
        label="Map for marking points",
    )
    with Row(gap=3, align="end"):
        yield Select(EmbedsState.zoom, ZOOMS, label="Zoom")
        yield Button("Clear", variant="outline", icon="eraser", on_click=EmbedsState.clear_stops)
    yield Text(s.embeds.last, muted=True, size="sm")


@docs("embeds", "Map")
def map_page(s):
    shown = (
        demo(map_basic, "Default", "The tiles come from OpenStreetMap: they need internet.", width=34),
        demo(
            map_clicks,
            "Interactive",
            "`on_click` receives `(lat, lon)` and `on_marker` the `Marker`. `zoom` and `markers` "
            "change without rebuilding the map.",
            width=34,
        ),
    )
    yield page(
        "Map",
        "A Leaflet map with markers (Leaflet ships in the package and loads only when it appears).",
        *shown,
        also=("Marker",),
        props={
            "center": "`(latitude, longitude)` of the center.",
            "zoom": "From 0 (world) to 19 (street).",
            "markers": "List of `Marker(lat, lon, label)` or tuples.",
            "height": "Map height: `20rem`, `300`...",
            "label": "Description for screen readers.",
            "on_click": "Handler that receives the `(lat, lon)` of the clicked point.",
            "on_marker": "Handler that receives the clicked `Marker`.",
        },
    )
