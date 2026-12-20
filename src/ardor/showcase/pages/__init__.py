"""The page groups. Each module registers its own with `@docs(group, Component)`.

To add a group: create `pages/<group>.py`, import it here and put its sub-state in `state.py`.
"""

# ruff: noqa: F401 - importing already registers the pages; the modules need not be in __all__
from . import (
    actions,
    blocks,
    board,
    charts,
    chat,
    chat_assistant,
    chat_llm,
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
    flow,
    graph,
    grid,
    inputs,
    layout,
    layout_b,
    overlay,
    timepicker,
    transfer,
    treetable,
    whiteboard,
    windows,
)

__all__ = ["actions", "inputs"]
