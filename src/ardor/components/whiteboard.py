"""Whiteboard: quadro branco infinito para desenhar formas, setas, traço livre, texto e notas.

As formas ficam no estado da app (uma tupla de `Shape`). A página edita localmente (mover, redimensionar, desfazer,
pan e zoom não passam pelo Python) e manda a lista inteira ao soltar o ponteiro; o Python valida tudo.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any, Literal

from ..icons import icon_svg
from ..tree import UNSET, Node, bind
from ._validate import _clean_handler

type Handler = Callable[..., Any]
type ShapeType = Literal["rect", "ellipse", "diamond", "line", "arrow", "pen", "text", "note"]
type Tool = Literal["select", "hand", "rect", "ellipse", "diamond", "line", "arrow", "pen", "text", "note", "eraser"]

SHAPE_TYPES = ("rect", "ellipse", "diamond", "line", "arrow", "pen", "text", "note")
TOOLS = ("select", "hand", "rect", "ellipse", "diamond", "line", "arrow", "pen", "text", "note", "eraser")
COLORS = ("default", "primary", "destructive", "success", "warning", "info")
MAX_SHAPES = 2000  # formas no quadro
MAX_POINTS = 2000  # pontos de um traço livre
MAX_TOTAL_POINTS = 200_000  # pontos de todos os traços do quadro juntos
MAX_TEXT = 2000  # caracteres do texto de uma forma
MAX_ID = 64  # caracteres do id
MAX_COORD = 1_000_000  # limite de cada coordenada e tamanho, em unidades do quadro
FIELDS = frozenset({"id", "type", "x", "y", "w", "h", "points", "text", "color", "fill"})
ICONS = {
    "select": "mouse-pointer-2",
    "hand": "hand",
    "rect": "square",
    "ellipse": "circle",
    "diamond": "diamond",
    "line": "minus",
    "arrow": "arrow-up-right",
    "pen": "pencil",
    "text": "type",
    "note": "sticky-note",
    "eraser": "eraser",
    "undo": "undo-2",
    "redo": "redo-2",
    "plus": "plus",
    "fit": "maximize",
    "fill": "paint-bucket",
}


def _number(value: Any, name: str) -> int | float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} precisa ser um número finito")
    if abs(value) > MAX_COORD:  # antes do isfinite: `math.isfinite(10**400)` estoura
        raise ValueError(f"{name} fora do limite de ±{MAX_COORD}")
    if not math.isfinite(value):
        raise ValueError(f"{name} precisa ser um número finito")
    return value


@dataclass(frozen=True, slots=True)
class Shape:
    """Uma forma do `Whiteboard`. `id` é único no quadro; `type` é um de `SHAPE_TYPES`.

    `x`, `y` é o canto de cima à esquerda (em `line` e `arrow`, o início; `w`, `h` vai até o fim e pode ser
    negativo). `points` só existe no traço livre (`pen`) e fica relativo a `x`, `y`. `color` é um token do tema
    (`COLORS`); `fill` preenche retângulo, elipse e losango. `text` aparece dentro da forma (nunca é HTML).
    """

    id: str
    type: ShapeType
    x: float = 0
    y: float = 0
    w: float = 0
    h: float = 0
    points: tuple[tuple[float, float], ...] = ()
    text: str = ""
    color: str = "default"
    fill: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not 0 < len(self.id) <= MAX_ID:
            raise ValueError(f"id da forma precisa ser um texto de 1 a {MAX_ID} letras")
        if self.type not in SHAPE_TYPES:
            raise ValueError(f"tipo {self.type!r} desconhecido; use {', '.join(SHAPE_TYPES)}")
        if self.color not in COLORS:
            raise ValueError(f"cor {self.color!r} desconhecida; use {', '.join(COLORS)}")
        if not isinstance(self.text, str) or len(self.text) > MAX_TEXT:
            raise ValueError(f"texto precisa ter no máximo {MAX_TEXT} letras")
        if not isinstance(self.fill, bool):
            raise ValueError("fill precisa ser verdadeiro ou falso")
        for name in ("x", "y", "w", "h"):
            _number(getattr(self, name), name)
        if not isinstance(self.points, (list, tuple)) or len(self.points) > MAX_POINTS:
            raise ValueError(f"points precisa ser uma lista de até {MAX_POINTS} pontos")
        if self.points and self.type != "pen":
            raise ValueError("só o traço livre (pen) tem points")
        pairs = []
        for point in self.points:
            if not isinstance(point, (list, tuple)) or len(point) != 2:
                raise ValueError("cada ponto é um par (x, y)")
            pairs.append((_number(point[0], "ponto x"), _number(point[1], "ponto y")))
        object.__setattr__(self, "points", tuple(pairs))

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "type": self.type,
            "x": self.x,
            "y": self.y,
            "w": self.w,
            "h": self.h,
            "points": [list(p) for p in self.points],
            "text": self.text,
            "color": self.color,
            "fill": self.fill,
        }


def _check_all(shapes: Iterable[Any]) -> tuple[Shape, ...]:
    items = tuple(shapes)
    if len(items) > MAX_SHAPES:
        raise ValueError(f"o quadro aceita até {MAX_SHAPES} formas")
    if not all(isinstance(s, Shape) for s in items):
        raise ValueError("o quadro só guarda `Shape`")
    if len({s.id for s in items}) != len(items):
        raise ValueError("os `id` das formas precisam ser únicos")
    if sum(len(s.points) for s in items) > MAX_TOTAL_POINTS:
        raise ValueError(f"o quadro aceita até {MAX_TOTAL_POINTS} pontos de traço no total")
    return items


def _clean_shapes(data: Any) -> tuple[Shape, ...]:
    """O que a página mandou (lista de dicts) como tupla de `Shape`; `ValueError` se algo não vale."""
    if not isinstance(data, (list, tuple)) or len(data) > MAX_SHAPES:
        raise ValueError("lista de formas inválida")
    items: list[Shape] = []
    points = 0
    for raw in data:
        if not isinstance(raw, dict) or not set(raw) <= FIELDS:
            raise ValueError("forma inválida")
        try:
            items.append(Shape(**raw))
        except TypeError as exc:  # campo faltando (`id` ou `type`)
            raise ValueError("forma inválida") from exc
        points += len(items[-1].points)
        if points > MAX_TOTAL_POINTS:  # recusa cedo, sem validar o resto
            raise ValueError(f"o quadro aceita até {MAX_TOTAL_POINTS} pontos de traço no total")
    return _check_all(items)


class Whiteboard(Node):
    """Quadro branco infinito: barra de ferramentas, cores, pan e zoom, seleção, desfazer e edição de texto.

    `Whiteboard(Board.shapes)` liga a tupla de `Shape` a um campo do estado e grava sozinho; `Whiteboard(shapes,
    on_change=Board.draw)` chama `draw(state, shapes)` no lugar. A página manda a lista toda ao soltar o ponteiro,
    já validada (`ValueError` recusa a mudança). `tool` é a ferramenta de partida (`TOOLS`); `readonly=True` só deixa
    pan e zoom; `grid=False` tira a grade de pontos; `height` é a altura do quadro. Atalhos: V mão H, R, O, D, L, A,
    P, T, N, E; Delete apaga, Ctrl+D duplica, Ctrl+A tudo, setas movem, Ctrl+Z desfaz, Esc volta a selecionar.
    """

    kind = "whiteboard"

    def __init__(
        self,
        shapes: Any = (),
        *,
        on_change: Handler | None = None,
        tool: Tool = "select",
        readonly: bool = False,
        grid: bool = True,
        height: int | str = "30rem",
        label: str = "Quadro branco",
        value: Any = UNSET,
        **props: Any,
    ) -> None:
        if tool not in TOOLS:
            raise ValueError(f"ferramenta {tool!r} desconhecida; use {', '.join(TOOLS)}")
        current, setter = bind(shapes, kind="Whiteboard")
        items = _check_all(current or ())
        super().__init__(
            shapes=[s.to_json() for s in items],
            tool=tool,
            readonly=True if readonly else None,
            grid=grid,
            height=height,
            label=label,
            icons={name: icon_svg(icon) for name, icon in ICONS.items()},
            **props,
        )
        self.on(
            "change",
            on_change or _clean_handler(_clean_shapes, setter),
            value,
            clean=_clean_shapes if on_change else None,
        )
