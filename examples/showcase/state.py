"""O estado da vitrine: a moldura (barra, busca, aparência) e um sub-estado por grupo para as demos."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any

from ardor import Look, State, copy, set_theme, toast

from .kit import DemoUi
from .pages.actions import ActionsState
from .pages.inputs import InputsState

type Handler = Callable[..., Any]


class Showcase(State):
    collapsed: bool = False
    palette: bool = False
    look_open: bool = False
    look: Look = Look(mode="light")
    ui: DemoUi = DemoUi()
    # um sub-estado por grupo de demos: ao escrever um grupo novo, acrescente a linha dele aqui
    actions: ActionsState = ActionsState()
    inputs: InputsState = InputsState()

    def toggle_sidebar(self) -> None:
        self.collapsed = not self.collapsed

    def toggle_theme(self) -> None:
        mode = "light" if self.look.mode == "dark" else "dark"
        self.look = replace(self.look, mode=mode)
        set_theme(mode)

    def open_look(self) -> None:
        self.look_open = True

    def open_palette(self) -> None:
        self.palette = True

    def reset_look(self) -> None:
        self.look = Look(mode=self.look.mode)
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
    Binding("Ctrl+,", "Abrir a personalização", "Geral", Showcase.open_look),
    Binding("Alt+←", "Página anterior", "Navegação", DemoUi.previous_page),
    Binding("Alt+→", "Próxima página", "Navegação", DemoUi.next_page),
    Binding("↑ ↓", "Mover na lista da busca", "Busca"),
    Binding("Enter", "Abrir o item escolhido", "Busca"),
    Binding("Esc", "Fechar a busca, o painel ou o diálogo", "Busca"),
    Binding("Tab", "Ir para o próximo controle de uma demo", "Demos"),
    Binding("← →", "Trocar de aba (Preview e Código)", "Demos"),
)


def app_keys() -> dict[str, Handler]:
    names = {"←": "arrowleft", "→": "arrowright"}
    return {"+".join(names.get(part, part) for part in b.keys.split("+")): b.handler for b in BINDINGS if b.handler}
