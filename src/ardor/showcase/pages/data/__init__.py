"""Data: one module per page; importing the package registers the pages."""

from . import (
    data_grid,
    data_table,
    data_view,
    event_calendar,
    list,
    log,
    pagination,
    table,
    tree,
    tree_table,
)

__all__ = [
    "data_grid",
    "data_table",
    "data_view",
    "event_calendar",
    "list",
    "log",
    "pagination",
    "table",
    "tree",
    "tree_table",
]
