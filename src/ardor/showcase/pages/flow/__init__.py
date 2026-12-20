"""Flow and graph: one module per page; importing the package registers the pages."""

from . import (
    flow_editor,
    graph,
)

__all__ = [
    "flow_editor",
    "graph",
]
