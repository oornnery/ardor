"""The embeds group state: what its demos change."""

from __future__ import annotations

from ardor import Field, Marker, State, toast

SAMPLE = "graph TD\n    Python --> ardor\n    ardor --> Window"
STOPS = (Marker(40.7580, -73.9855, "Times Square"), Marker(40.7829, -73.9654, "Central Park"))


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
