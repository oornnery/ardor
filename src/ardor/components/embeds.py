"""Componentes que usam uma lib JS de um pacote extra, carregada só quando aparecem na tela:
`Mermaid` (extra `pyardor[mermaid]`) e `Map` (extra `pyardor[map]`, com tiles do OpenStreetMap, que precisam de rede).
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from typing import Any, NamedTuple

from .. import vendor
from ..tree import Node


class Marker(NamedTuple):
    """Ponto no mapa. `label` aparece ao clicar (popup) e como dica do marcador."""

    lat: float
    lon: float
    label: str = ""


def _coords(lat: Any, lon: Any) -> tuple[float, float]:
    try:
        point = float(lat), float(lon)
    except TypeError, ValueError:
        raise ValueError(f"Map: coordenada precisa ser número, veio {(lat, lon)!r}") from None
    if not (math.isfinite(point[0]) and math.isfinite(point[1]) and abs(point[0]) <= 90 and abs(point[1]) <= 180):
        raise ValueError(f"Map: latitude em [-90, 90] e longitude em [-180, 180], veio {(lat, lon)!r}")
    return point


def _marker(item: Marker | tuple[Any, ...]) -> Marker:
    lat, lon = _coords(*item[:2])
    return Marker(lat, lon, str(item[2]) if len(item) > 2 else "")


class Mermaid(Node):
    """Diagrama mermaid (fluxograma, sequência, gantt...), com o tema claro/escuro da app.

    `Mermaid("graph TD; A-->B")`. Sintaxe inválida mostra uma mensagem no lugar do diagrama.
    `label` é o texto para leitor de tela.
    """

    kind = "mermaid"

    def __init__(self, code: str, *, label: str | None = None, **props: Any) -> None:
        vendor.require("mermaid", "Mermaid")
        super().__init__(code=code, label=label, **props)


class Map(Node):
    """Mapa Leaflet com tiles do OpenStreetMap.

    `Map(center=(-23.55, -46.63), zoom=13, markers=[Marker(-23.56, -46.65, "Paulista")], on_click=Dash.pick)`

    `on_click` recebe `(lat, lon)` do ponto clicado; `on_marker` recebe o `Marker`. `center`, `zoom` e
    `markers` mudam por patch, sem recriar o mapa. Um marcador pode ser tupla `(lat, lon)` ou `(lat, lon, rótulo)`.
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
        vendor.require("leaflet", "Map")
        if isinstance(zoom, bool) or not isinstance(zoom, int) or not 0 <= zoom <= 19:
            raise ValueError(f"Map: zoom é um inteiro de 0 a 19, veio {zoom!r}")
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
