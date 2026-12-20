"""External: one module per page; importing the package registers the pages."""

from . import (
    map,
    mermaid,
)

__all__ = [
    "map",
    "mermaid",
]
