"""Actions: one module per page; importing the package registers the pages."""

from . import (
    button,
    button_group,
    fab,
    link,
    toggle,
    toggle_group,
)

__all__ = [
    "button",
    "button_group",
    "fab",
    "link",
    "toggle",
    "toggle_group",
]
