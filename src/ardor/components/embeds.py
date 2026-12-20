"""Components that use a JS lib from an extra package, loaded only when they appear on screen:
`Mermaid` and `Map` (with OpenStreetMap tiles, which need network).
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from typing import Any, NamedTuple

from ..tree import Node


class Marker(NamedTuple):
    """Point on the map. `label` shows on click (popup) and as the marker tooltip."""

    lat: float
    lon: float
    label: str = ""


def _coords(lat: Any, lon: Any) -> tuple[float, float]:
    try:
        point = float(lat), float(lon)
    except TypeError, ValueError:
        raise ValueError(f"Map: coordinate must be a number, got {(lat, lon)!r}") from None
    if not (math.isfinite(point[0]) and math.isfinite(point[1]) and abs(point[0]) <= 90 and abs(point[1]) <= 180):
        raise ValueError(f"Map: latitude must be in [-90, 90] and longitude in [-180, 180], got {(lat, lon)!r}")
    return point


def _marker(item: Marker | tuple[Any, ...]) -> Marker:
    lat, lon = _coords(*item[:2])
    return Marker(lat, lon, str(item[2]) if len(item) > 2 else "")


class Mermaid(Node):
    """Mermaid diagram (flowchart, sequence, gantt...), with the app light/dark theme.

    `Mermaid("graph TD; A-->B")`. Invalid syntax shows a message in place of the diagram.
    `label` is the text for screen readers.
    """

    kind = "mermaid"

    def __init__(self, code: str, *, label: str | None = None, **props: Any) -> None:
        super().__init__(code=code, label=label, **props)


class Map(Node):
    """Leaflet map with OpenStreetMap tiles.

    `Map(center=(-23.55, -46.63), zoom=13, markers=[Marker(-23.56, -46.65, "Paulista")], on_click=Dash.pick)`

    `on_click` receives `(lat, lon)` of the clicked point; `on_marker` receives the `Marker`. `center`, `zoom` and
    `markers` change by patch, without recreating the map. A marker can be a `(lat, lon)` or `(lat, lon, label)` tuple.
    """

    kind = "map"

    def __init__(
        self,
        center: tuple[float, float] = (0.0, 0.0),
        zoom: int = 13,
        markers: Iterable[Marker | tuple[Any, ...]] = (),
        *,
        height: str | int = "20rem",
        label: str | None = None,
        on_click: Callable[..., Any] | None = None,
        on_marker: Callable[..., Any] | None = None,
        **props: Any,
    ) -> None:
        if isinstance(zoom, bool) or not isinstance(zoom, int) or not 0 <= zoom <= 19:
            raise ValueError(f"Map: zoom must be an integer from 0 to 19, got {zoom!r}")
        points = tuple(_marker(m) for m in markers)
        super().__init__(center=_coords(*center), zoom=zoom, markers=points, height=height, label=label, **props)
        self.data = points
        self.on("click", on_click).on("marker", on_marker)

    def transform_event(self, name: str, data: Any) -> Any:
        if name == "marker":
            ok = isinstance(data, int) and not isinstance(data, bool) and 0 <= data < len(self.data)
            return self.data[data] if ok else None
        if name == "click" and isinstance(data, list) and len(data) == 2:
            try:
                return _coords(*data)
            except ValueError:
                return None
        return None
