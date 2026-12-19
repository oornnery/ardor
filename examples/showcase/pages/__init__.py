"""Os grupos de páginas. Cada módulo registra as suas com `@docs(grupo, Componente)`.

Para adicionar um grupo: crie `pages/<grupo>.py`, importe-o aqui e ponha o sub-estado dele em `state.py`.
"""

from . import actions, inputs

__all__ = ["actions", "inputs"]
