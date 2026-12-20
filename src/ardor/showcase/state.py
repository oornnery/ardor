"""O estado da vitrine: a moldura (barra, busca, aparência) e um sub-estado por grupo para as demos."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ardor import Look, State, copy, toast

from .kit import DemoUi, reset_look, set_app_mode
from .pages.actions import ActionsState
from .pages.blocks import BlocksState
from .pages.board import BoardState
from .pages.charts import ChartsState
from .pages.chat import ChatState
from .pages.choice import ChoiceState
from .pages.chrome import ChromeState
from .pages.content import ContentState
from .pages.custom import CustomState
from .pages.data import DataState
from .pages.diff import DiffState
from .pages.effects import EffectsState
from .pages.external import EmbedsState
from .pages.flow import FlowState
from .pages.graph import GraphState
from .pages.grid import GridState
from .pages.inputs import InputsState
from .pages.layout import LayoutState
from .pages.overlay import OverlayState
from .pages.timepicker import TimeState
from .pages.transfer import TransferState
from .pages.treetable import TreeTableState
from .pages.whiteboard import WhiteboardState
from .pages.windows import WindowsState

type Handler = Callable[..., Any]


class Showcase(State):
    collapsed: bool = False
    palette: bool = False
    themes_open: bool = False
    shortcuts_open: bool = False
    look: Look = Look(mode="light")
    ui: DemoUi = DemoUi()
    # um sub-estado por grupo de demos: ao escrever um grupo novo, acrescente a linha dele aqui
    actions: ActionsState = ActionsState()
    inputs: InputsState = InputsState()
    choice: ChoiceState = ChoiceState()
    chat: ChatState = ChatState()
    overlay: OverlayState = OverlayState()
    chrome: ChromeState = ChromeState()
    charts: ChartsState = ChartsState()
    embeds: EmbedsState = EmbedsState()
    effects: EffectsState = EffectsState()
    windows: WindowsState = WindowsState()
    custom: CustomState = CustomState()
    layout: LayoutState = LayoutState()
    content: ContentState = ContentState()
    data: DataState = DataState()
    diff: DiffState = DiffState()
    blocks: BlocksState = BlocksState()
    board: BoardState = BoardState()
    flow: FlowState = FlowState()
    graph: GraphState = GraphState()
    grid: GridState = GridState()
    transfer: TransferState = TransferState()
    timepicker: TimeState = TimeState()
    treetable: TreeTableState = TreeTableState()
    whiteboard: WhiteboardState = WhiteboardState()

    def toggle_sidebar(self) -> None:
        self.collapsed = not self.collapsed

    def toggle_theme(self) -> None:
        set_app_mode(self, "light" if self.look.mode == "dark" else "dark")

    def open_themes(self) -> None:
        self.themes_open = True

    def open_shortcuts(self) -> None:
        self.shortcuts_open = True

    def open_palette(self) -> None:
        self.palette = True

    def reset_look(self) -> None:
        reset_look(self)
        toast("Aparência restaurada")

    def copy_text(self, text: str) -> None:
        copy(text)
        toast("Copiado", description=text)


@dataclass(frozen=True, slots=True)
class Binding:
    """Um atalho da app: a tecla, o que ele faz e (se a app o trata) o handler."""

    keys: str
    label: str
    group: str
    handler: Handler | None = None


BINDINGS = (
    Binding("Ctrl+K", "Buscar páginas e ações", "Geral"),  # a CommandPalette abre sozinha
    Binding("Ctrl+B", "Recolher ou abrir a barra lateral", "Geral", Showcase.toggle_sidebar),
    Binding("Ctrl+D", "Trocar o tema claro e escuro", "Geral", Showcase.toggle_theme),
    Binding("Ctrl+,", "Abrir os temas", "Geral", Showcase.open_themes),
    Binding("Ctrl+/", "Ver os atalhos", "Geral", Showcase.open_shortcuts),
    Binding("Alt+←", "Página anterior", "Navegação", DemoUi.previous_page),
    Binding("Alt+→", "Próxima página", "Navegação", DemoUi.next_page),
    Binding("↑ ↓", "Mover na lista", "Paleta de comandos"),
    Binding("Enter", "Abrir o item escolhido", "Paleta de comandos"),
    Binding("Esc", "Fechar a paleta, o painel ou o diálogo", "Paleta de comandos"),
    Binding("Tab", "Ir para o próximo controle", "Demos"),
    Binding("← →", "Trocar de aba (Preview e Código)", "Demos"),
)


def app_keys() -> dict[str, Handler]:
    names = {"←": "arrowleft", "→": "arrowright"}
    return {"+".join(names.get(part, part) for part in b.keys.split("+")): b.handler for b in BINDINGS if b.handler}
