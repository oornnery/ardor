"""Janelas: `open_window`, `close_window`, `window_open` e `TitleBar`. A janela extra mostra o mesmo estado."""

from __future__ import annotations

from ardor import Badge, Button, Column, Row, State, Text, TitleBar, close_window, open_window, window_open

from ..kit import demo, page
from ..registry import docs

INSPECTOR = "inspetor"


class WindowsState(State):
    count: int = 0

    def add(self) -> None:
        self.count += 1

    def toggle(self) -> None:
        if window_open(INSPECTOR):
            close_window(INSPECTOR)
        else:
            open_window(INSPECTOR, title="Inspetor", size=(360, 260), frameless=True)


def inspector(s):
    """A view da janela extra: registrada em `App(windows={"inspetor": inspector})`."""
    with Column(gap=0, grow=True):
        yield TitleBar("Inspetor")
        with Column(gap=3, pad=6, align="center"):
            yield Text("O mesmo estado, em outra janela", muted=True, size="sm")
            yield Badge(f"contador: {s.windows.count}", tone="outline")
            yield Button("Somar daqui", icon="plus", on_click=WindowsState.add)


def window_basic(s):
    with Row(gap=2, align="center", wrap=True, justify="center"):
        opened = window_open(INSPECTOR)
        yield Button(
            "Fechar o inspetor" if opened else "Abrir o inspetor",
            icon="app-window",
            variant="outline",
            on_click=WindowsState.toggle,
        )
        yield Button("Somar", icon="plus", on_click=WindowsState.add)
        yield Badge(f"contador: {s.windows.count}", tone="outline")


@docs("effects", "open_window")
def open_window_page(s):
    yield page(
        "open_window",
        "Abre uma janela extra declarada em `App(windows={...})`. Ela mostra o mesmo estado: uma mudança "
        "atualiza todas. `close_window(nome)` fecha e `window_open(nome)` diz se está aberta. Só no app nativo.",
        demo(
            window_basic,
            "Padrão",
            "Some aqui e veja o inspetor mudar; some lá e veja aqui. Fechar a janela principal fecha todas.",
        ),
        props={
            "name": "O nome dado em `App(windows=...)`.",
            "title": "O título da janela.",
            "size": "`(largura, altura)` em pixels.",
            "frameless": "Sem a moldura do sistema; use com `TitleBar`.",
        },
        also=("close_window", "window_open"),
    )


def titlebar_basic(s):
    with Column(width="100%", css={"border": "1px solid var(--border)", "border-radius": "var(--radius)"}):
        with TitleBar("Notas"):
            yield Badge("rascunho", tone="outline")
        with Column(pad=6):
            yield Text("Conteúdo da janela.", muted=True, size="sm")


@docs("chrome", "TitleBar")
def titlebar_page(s):
    yield page(
        "TitleBar",
        "A barra de título de uma janela sem moldura (`App(frameless=True)`): arrasta a janela pelo título, "
        "filhos à direita e os botões minimizar, maximizar e fechar.",
        demo(
            titlebar_basic,
            "Padrão",
            "Esta vitrine tem moldura, então aqui aparece só a barra com o título. "
            "Abra o inspetor na página `open_window` para ver os botões.",
            width=30,
        ),
        props={"title": "O texto; sem ele, usa o título da janela."},
    )
