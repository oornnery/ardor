"""The Map page."""

from __future__ import annotations

from ardor import Button, Map, Row, Select, Text

from ...components import demo, page
from ...registry import docs
from .state import STOPS, EmbedsState

TIMES_SQUARE = (40.7580, -73.9855)
MIDTOWN = (40.7484, -73.9857)
ZOOMS = [(11, "City"), (13, "District"), (16, "Street")]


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
