"""Whiteboard: quadro branco infinito."""

from __future__ import annotations

from ardor import Button, Row, Shape, State, Text, Whiteboard

from ..kit import demo, page
from ..registry import docs

DRAWING = (
    Shape("idea", "note", 120, 110, 170, 110, text="Ideia: quadro branco\npara pensar em voz alta", color="warning"),
    Shape("a", "rect", 380, 120, 150, 70, text="Entrada", color="primary", fill=True),
    Shape("b", "diamond", 600, 100, 150, 110, text="Válido?", color="info"),
    Shape("c", "ellipse", 840, 120, 130, 70, text="Salvar", color="success", fill=True),
    Shape("d", "rect", 600, 300, 150, 70, text="Erro", color="destructive"),
    Shape("l1", "arrow", 530, 155, 70, 0),
    Shape("l2", "arrow", 750, 155, 90, 0, color="success"),
    Shape("l3", "arrow", 675, 210, 0, 90, color="destructive"),
    Shape("t", "text", 380, 320, 190, 42, text="Arraste, redimensione,\nclique duas vezes para editar."),
    Shape("p", "pen", 160, 290, 140, 60, points=((0, 40), (30, 0), (60, 55), (90, 5), (140, 50)), color="primary"),
)


class WhiteboardState(State):
    shapes: tuple[Shape, ...] = DRAWING

    def clear(self) -> None:
        self.shapes = ()

    def reset(self) -> None:
        self.shapes = DRAWING


def board_basic(s):
    yield Whiteboard(WhiteboardState.shapes, height="26rem", key="wb-main")
    with Row(justify="between"):
        yield Text(f"{len(s.whiteboard.shapes)} forma(s) no estado", muted=True, size="sm")
        with Row(gap=2):
            yield Button("Restaurar", variant="outline", size="sm", on_click=WhiteboardState.reset)
            yield Button("Limpar", variant="outline", size="sm", on_click=WhiteboardState.clear)


def board_readonly(s):
    yield Whiteboard(s.whiteboard.shapes, readonly=True, grid=False, height="15rem", label="Quadro só de leitura")


@docs("board", "Whiteboard")
def whiteboard(s):
    yield page(
        "Whiteboard",
        "Quadro branco infinito para desenhar: formas, setas, traço livre, texto e notas adesivas. Pan e zoom são "
        "locais da página; as formas vão ao estado quando você solta o ponteiro.",
        demo(
            board_basic,
            "Quadro",
            "Barra de cima: V seleciona, H é a mão, R retângulo, O elipse, D losango, L linha, A seta, P lápis, "
            "T texto, N nota, E borracha. Ctrl+roda dá zoom no cursor; mão, Espaço+arrastar ou botão do meio fazem "
            "pan. Setas movem (Shift = mais), Delete apaga, Ctrl+D duplica, Ctrl+A seleciona tudo, Ctrl+Z desfaz.",
        ),
        demo(board_readonly, "Só de leitura", "`readonly=True` só deixa pan e zoom; aqui espelha o quadro de cima."),
        props={
            "shapes": "Tupla de `Shape` (campo do estado, que grava sozinho) ou valor fixo com `on_change`.",
            "on_change": "Handler `(state, shapes)` com a lista toda, já validada, ao soltar o ponteiro.",
            "tool": "Ferramenta inicial: select, hand, rect, ellipse, diamond, line, arrow, pen, text, note, eraser.",
            "readonly": "`True` só deixa pan e zoom.",
            "grid": "`False` tira a grade de pontos.",
            "height": "Altura do quadro.",
            "label": "Nome do quadro para leitores de tela.",
        },
        also=("Shape",),
    )
