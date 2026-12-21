"""Editor: one module per page; importing the package registers the pages."""

from . import (
    backlinks,
    block_editor,
    outline,
)

__all__ = [
    "backlinks",
    "block_editor",
    "outline",
]
