"""Chrome: one module per page; importing the package registers the pages."""

from . import (
    appearance,
    desktop,
    file_drop,
    file_upload,
    search_button,
    shortcuts,
    theme_toggle,
    title_bar,
)

__all__ = [
    "appearance",
    "desktop",
    "file_drop",
    "file_upload",
    "search_button",
    "shortcuts",
    "theme_toggle",
    "title_bar",
]
