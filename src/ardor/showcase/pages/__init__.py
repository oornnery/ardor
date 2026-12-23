"""The page groups: one package per registry group, one module per component page (`@docs(group, Name)`).

Home and Settings are fixed pages (`home.py`, `settings.py`), wired in `app.py`.
"""

from . import (
    actions,
    blocks,
    board,
    charts,
    chat,
    choice,
    chrome,
    content,
    custom,
    data,
    effects,
    embeds,
    flow,
    inputs,
    layout,
    overlay,
    templates,
)

__all__ = [
    "actions",
    "blocks",
    "board",
    "charts",
    "chat",
    "choice",
    "chrome",
    "content",
    "custom",
    "data",
    "effects",
    "embeds",
    "flow",
    "inputs",
    "layout",
    "overlay",
    "templates",
]
