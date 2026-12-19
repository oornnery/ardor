"""Duas janelas sem moldura com o mesmo estado: a principal e um inspetor que mostra o estado ao vivo.

uv run python examples/windows.py
uv run python examples/windows.py --screenshot /tmp/janelas.png --size 900x600

A `TitleBar` arrasta a janela pelo título e traz os botões minimizar, maximizar e fechar. Fechar a principal
fecha a app; fechar o inspetor pelo X volta o botão para "Abrir inspetor". No `--web` não há segunda janela.
"""

import json

from ardor import (
    App,
    Button,
    Code,
    Column,
    Field,
    Input,
    Row,
    State,
    Text,
    ThemeToggle,
    TitleBar,
    close_window,
    open_window,
    window_open,
)

INSPECTOR = "inspector"


class Board(State):
    count: int = 0
    note: Field = Field("Olá, janelas")

    def inc(self) -> None:
        self.count += 1

    def dec(self) -> None:
        self.count -= 1

    def reset(self) -> None:
        self.count = 0

    def inspector(self) -> None:
        if window_open(INSPECTOR):
            close_window(INSPECTOR)
        else:
            open_window(INSPECTOR, title="Inspetor", size=(420, 520), frameless=True)


def view(s: Board):
    with Column(gap=0, grow=True):
        with TitleBar("Janelas"):
            label = "Fechar inspetor" if window_open(INSPECTOR) else "Abrir inspetor"
            yield Button(label, icon="panel-right", variant="ghost", size="sm", on_click=Board.inspector, key="inspect")
            yield ThemeToggle()
        with Column(align="center", justify="center", grow=True, gap=4, pad=6):
            yield Text(str(s.count), size="xl", weight="bold", key="value")
            with Row(gap=2):
                yield Button(icon="minus", on_click=Board.dec, variant="outline", tooltip="Diminuir")
                yield Button(icon="plus", on_click=Board.inc, tooltip="Aumentar")
            yield Input(s.note, label="Nota", key="note", width=72)


def inspector(s: Board):
    with Column(gap=0, grow=True):
        yield TitleBar()  # sem título: usa o da janela ("Inspetor")
        with Column(gap=3, pad=4):
            yield Text("O mesmo estado da janela principal, atualizado a cada mudança.", muted=True)
            yield Code(
                json.dumps({"count": s.count, "note": s.note.value}, indent=2, ensure_ascii=False),
                lang="json",
                key="state",
            )
            yield Button("Zerar daqui", on_click=Board.reset, variant="outline", key="reset")


WINDOWS = {INSPECTOR: inspector}

if __name__ == "__main__":
    App(Board(), view, windows=WINDOWS, title="Janelas", frameless=True, size=(900, 600)).run()
