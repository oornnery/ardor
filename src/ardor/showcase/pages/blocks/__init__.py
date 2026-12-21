"""Editor: one module per page; importing the package registers the pages."""

from . import (
    backlinks,
    block_editor,
    emoji_picker,
    markdown_editor,
    note_header,
    outline,
    properties,
    search_results,
    tag_list,
)

__all__ = [
    "backlinks",
    "block_editor",
    "emoji_picker",
    "markdown_editor",
    "note_header",
    "outline",
    "properties",
    "search_results",
    "tag_list",
]
