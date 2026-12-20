"""Quadros: Kanban e Tour."""

from __future__ import annotations

from ardor import (
    Badge,
    Button,
    Kanban,
    KanbanCard,
    KanbanColumn,
    KanbanMove,
    Row,
    State,
    Text,
    Tour,
    TourStep,
    toast,
)

from ..kit import demo, page
from ..registry import docs

SPRINT = (
    KanbanColumn(
        "todo",
        "A fazer",
        (
            KanbanCard("t1", "Desenhar a tela de login", "Rascunho no Figma, com o estado de erro.", "Design", "info"),
            KanbanCard("t2", "Migrar a tabela de pedidos", "Índices novos e backfill.", "Banco", "outline"),
            KanbanCard("t3", "Escrever o guia de início"),
        ),
    ),
    KanbanColumn(
        "doing",
        "Em andamento",
        (KanbanCard("d1", "API de pagamentos", "Webhook e conferência de assinatura.", "Urgente", "destructive"),),
    ),
    KanbanColumn(
        "done",
        "Feito",
        (
            KanbanCard("f1", "Configurar o CI", "Matriz de Python e de sistemas.", "Pronto", "success"),
            KanbanCard("f2", "Tema escuro"),
        ),
    ),
)
TOUR = (
    TourStep("tour-new", "Novo cartão", "Comece por aqui: cada cartão é uma tarefa do quadro."),
    TourStep("tour-badge", "Contagem", "Mostra quantos cartões estão abertos agora.", side="top"),
    TourStep("tour-filter", "Filtro", "Use o filtro para achar um cartão pelo título.", side="bottom"),
)
TOUR_SIDES = (
    TourStep("tour-left", "À direita", "O balão fica ao lado do alvo.", side="right"),
    TourStep("tour-right", "À esquerda", "Sem espaço no lado pedido, ele vira para o oposto.", side="left"),
)


class BoardState(State):
    columns: tuple[KanbanColumn, ...] = SPRINT
    last: str = "Arraste um cartão, ou use Espaço e as setas."
    tour: int | None = None
    sides: int | None = None
    done: bool = False

    def move(self, move: KanbanMove) -> None:
        card, column, index = move
        title = next(c.title for c in self.columns if c.id == column)
        self.columns = move.apply(self.columns)
        self.last = f"{card.title}: {title}, posição {index + 1}"

    def start_tour(self) -> None:
        self.tour = 0

    def start_sides(self) -> None:
        self.sides, self.done = 0, False

    def go_sides(self, index: int) -> None:
        self.sides = index

    def end_sides(self) -> None:
        self.sides, self.done = None, True
        toast("Tour encerrado")


# ---------------------------------------------------------------- Kanban


def kanban_basic(s):
    yield Kanban(s.board.columns, on_move=BoardState.move, label="Quadro do sprint")
    yield Text(s.board.last, muted=True, size="sm")


def kanban_readonly(s):
    yield Kanban(s.board.columns, label="Quadro só de leitura")


@docs("board", "Kanban")
def kanban(s):
    yield page(
        "Kanban",
        "Colunas com cartões. Arraste com o mouse (os vizinhos abrem espaço) ou use o teclado: Espaço pega e solta, "
        "as setas movem, Esc cancela, e cada passo é anunciado.",
        demo(kanban_basic, "Padrão", "`on_move` recebe um `KanbanMove`; `move.apply(colunas)` devolve o quadro novo."),
        demo(kanban_readonly, "Só de leitura", "Sem `on_move` os cartões não se arrastam."),
        props={
            "columns": "Lista de `KanbanColumn(id, title, cards=[KanbanCard(id, title, ...)])`.",
            "on_move": "Handler `(state, move)`; o Python confere ids e posição contra `columns`.",
            "filter": "Função `(cartão) -> bool` que esconde cartões sem tirá-los dos dados.",
            "label": "Nome do quadro para leitores de tela.",
        },
        also=("KanbanColumn", "KanbanCard", "KanbanMove"),
    )


# ---------------------------------------------------------------- Tour


def tour_basic(s):
    with Row(gap=3):
        yield Button("Novo cartão", icon="plus", key="tour-new")
        yield Badge("3 abertos", tone="secondary", key="tour-badge")
        yield Button("Filtrar", variant="outline", key="tour-filter")
        yield Button("Iniciar o tour", variant="ghost", on_click=BoardState.start_tour)
    yield Tour(TOUR, step=BoardState.tour)


def tour_sides(s):
    with Row(justify="between"):
        yield Button("Esquerda", variant="outline", key="tour-left")
        yield Button("Direita", variant="outline", key="tour-right")
    yield Button("Iniciar o tour", variant="ghost", on_click=BoardState.start_sides)
    yield Tour(TOUR_SIDES, step=s.board.sides, on_step=BoardState.go_sides, on_close=BoardState.end_sides)
    if s.board.done:
        yield Text("Tour concluído ou pulado.", muted=True, size="sm")


@docs("board", "Tour")
def tour(s):
    yield page(
        "Tour",
        "Passo a passo guiado: recorta o elemento do passo, com um balão de título, texto e navegação. "
        "Esc fecha, as setas navegam e o foco fica preso no balão.",
        demo(tour_basic, "Padrão", "`step=BoardState.tour` liga o campo: a gravação é automática."),
        demo(
            tour_sides,
            "Com handlers",
            "`on_step` e `on_close` no lugar da gravação; `side` põe o balão ao lado.",
            width=30,
        ),
        props={
            "steps": "Lista de `TourStep(target, title, text, side=)`; `target` é a `key` (ou o id) do elemento.",
            "step": "Índice do passo no estado (um campo ou um valor); `None` fecha.",
            "on_step": "Handler `(state, índice)`; validado contra `steps`.",
            "on_close": "Handler `(state)` de Esc, Pular e Concluir.",
        },
        also=("TourStep",),
    )
