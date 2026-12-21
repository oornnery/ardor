"""Custom: one module per page; importing the package registers the pages."""

from . import (
    element,
    html,
    js_component,
    raw,
)

__all__ = [
    "element",
    "html",
    "js_component",
    "raw",
]
