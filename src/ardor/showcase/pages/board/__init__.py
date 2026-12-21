"""Boards: one module per page; importing the package registers the pages."""

from . import (
    gantt,
    kanban,
    tour,
    whiteboard,
)

__all__ = [
    "gantt",
    "kanban",
    "tour",
    "whiteboard",
]
