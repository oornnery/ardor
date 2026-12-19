"""Barra de título própria para a janela sem moldura (`App(frameless=True)` ou `open_window(..., frameless=True)`)."""

from __future__ import annotations

from typing import Any

from ..effects import _frame, close_window, window
from ..icons import icon_svg
from ..tree import Node

_BUTTONS = ("minimize", "maximize", "close")


def _button(action: Any) -> str:
    """Valida o botão que a página mandou."""
    if action not in _BUTTONS:
        raise ValueError(f"botão de janela esperado: {', '.join(_BUTTONS)}")
    return action


def _press(state: Any, action: str) -> None:
    """Handler interno dos botões: age sobre a janela de onde veio o clique (fechar a principal fecha a app)."""
    if action == "close":
        close_window()
    else:
        window("minimize" if action == "minimize" else "toggle_maximize")


class TitleBar(Node):
    """A barra no topo de uma janela sem moldura: título, área de arrastar a janela, os filhos à direita e os
    botões minimizar, maximizar/restaurar e fechar. Duplo clique no título maximiza ou restaura.

    ```python
    App(Notes(), view, frameless=True)

    def view(s):
        with Column(gap=0):
            with TitleBar():          # sem título, usa o da janela
                yield ThemeToggle()
            ...
    ```

    Numa janela com moldura (e no `--web`) os botões não aparecem: fica só a barra com o título.
    """

    kind = "titlebar"

    def __init__(self, title: str | None = None, *children: Any, **props: Any) -> None:
        frame = _frame.get()
        controls = frame is not None and frame.frameless
        icons = {"minimize": "minus", "maximize": "square", "restore": "copy", "close": "x"} if controls else {}
        super().__init__(
            *children,
            title=title if title is not None else frame.title if frame else "",
            controls=controls or None,
            **{f"icon_{name}": icon_svg(icon) for name, icon in icons.items()},
            **props,
        )
        if controls:
            self.on("window", _press, clean=_button)
