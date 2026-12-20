"""Boards: one module per page; importing the package registers the pages."""

from . import (
    kanban,
    tour,
    whiteboard,
)

__all__ = [
    "kanban",
    "tour",
    "whiteboard",
]
