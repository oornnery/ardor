"""External: one module per page; importing the package registers the pages."""

from . import (
    code_editor,
    map,
    mermaid,
    pdf_view,
    terminal,
)

__all__ = [
    "code_editor",
    "map",
    "mermaid",
    "pdf_view",
    "terminal",
]
