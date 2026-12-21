"""External: one module per page; importing the package registers the pages."""

from . import (
    map,
    mermaid,
    terminal,
)

__all__ = [
    "map",
    "mermaid",
    "terminal",
]
