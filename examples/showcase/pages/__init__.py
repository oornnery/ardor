"""Os grupos de páginas. Cada módulo registra as suas com `@docs(grupo, Componente)`.

Para adicionar um grupo: crie `pages/<grupo>.py`, importe-o aqui e ponha o sub-estado dele em `state.py`.
"""

# ruff: noqa: F401 - importar já registra as páginas; os módulos não precisam estar em __all__
from . import (
    actions,
    board,
    charts,
    chat,
    choice,
    chrome,
    content,
    content_b,
    custom,
    data,
    diff,
    effects,
    effects_sys,
    external,
    inputs,
    layout,
    layout_b,
    overlay,
    timepicker,
    transfer,
    treetable,
    windows,
)

__all__ = ["actions", "inputs"]
