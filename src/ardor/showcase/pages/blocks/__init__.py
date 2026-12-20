"""Editor: one module per page; importing the package registers the pages."""

from . import (
    block_editor,
)

__all__ = [
    "block_editor",
]
