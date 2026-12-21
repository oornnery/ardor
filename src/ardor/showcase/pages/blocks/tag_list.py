"""The TagList page."""

from __future__ import annotations

from ardor import TagList, Text, count_tags

from ...components import demo, page
from ...registry import docs
from .note_samples import TAGGED
from .note_state import NoteState

TAGS = count_tags(TAGGED)


def tags_select(s):
    yield TagList(TAGS, s.note.tags, NoteState.pick_tags, key="tags")
    yield Text(f"Selected: {', '.join(s.note.tags) or 'none'}", muted=True, size="sm")


def tags_by_name(s):
    yield TagList(TAGS, s.note.tags, NoteState.pick_tags, sort="name", key="tags-name")


def tags_read_only():
    yield TagList(TAGS, ("python",))


@docs("blocks", "TagList")
def tag_list_page(s):
    yield page(
        "TagList",
        "Tags with how many notes hold each one. A click toggles it, so several can be selected. `count_tags` counts "
        "them from the tags of your notes.",
        demo(tags_select, "Select", "The handler gets the whole new selection, in the order picked."),
        demo(tags_by_name, "Sorted by name", '`sort="name"` in place of the count.'),
        demo(tags_read_only, "Read only", "With no `on_select` the tags are plain badges; the selected one is solid."),
        props={
            "tags": "`(name, count)` pairs, each name once. `count_tags(items)` makes them.",
            "selected": "The names that are selected; each must be in `tags`.",
            "on_select": "Handler `(state, selected)` with the new tuple of selected names.",
            "sort": '`"count"` (most used first) or `"name"`.',
        },
        also=("count_tags",),
    )
