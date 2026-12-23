"""Boards: one module per page; importing the package registers the pages."""

from . import (
    gantt,
    kanban,
    sortable,
    tour,
    whiteboard,
)

__all__ = [
    "gantt",
    "kanban",
    "sortable",
    "tour",
    "whiteboard",
]
