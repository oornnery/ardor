"""The NoteHeader page."""

from __future__ import annotations

from ardor import (
    BlockEditor,
    Button,
    Column,
    NoteHeader,
    Properties,
    Row,
    StatusBar,
    Text,
    text_stats,
)

from ...components import BOX, demo, page
from ...data.media import PHOTO_WARM
from ...registry import docs
from .note.samples import NOTE_FIELDS
from .note.state import NoteState


def header_editable(s):
    n = s.note
    yield NoteHeader(
        n.title,
        icon=n.icon,
        cover=n.cover,
        on_title=NoteState.rename,
        on_icon=NoteState.set_icon,
        on_cover=NoteState.set_cover,
    )
    with Row(gap=2):
        yield Button("Restore cover", variant="outline", size="sm", on_click=NoteState.set_cover, value="change")
        yield Text(f"Title: {n.title}. Last cover action: {n.cover_action or 'none'}", muted=True, size="sm")


def header_read_only():
    yield NoteHeader("Reading list", icon="📚", cover=PHOTO_WARM)


def header_bare(s):
    yield NoteHeader("Untitled", on_title=NoteState.rename, on_icon=NoteState.set_icon)


def header_aligned(s):
    n = s.note
    yield NoteHeader(n.title, icon=n.icon, on_title=NoteState.rename, inset="2rem")
    yield BlockEditor(n.note_blocks, gutter="2rem", on_change=NoteState.edit_note, key="aligned-editor")


def note_page(s):
    n = s.note
    words, chars, minutes = text_stats(n.note_blocks)
    with Column(gap=4, width="100%", css=BOX):
        yield NoteHeader(
            n.title,
            Properties(NOTE_FIELDS, dict(n.note_values), NoteState.set_note_prop),
            icon=n.icon,
            cover=n.cover or None,
            on_title=NoteState.rename,
            on_icon=NoteState.set_icon,
            on_cover=NoteState.set_cover,
        )
        yield BlockEditor(n.note_blocks, on_change=NoteState.edit_note, key="note-editor")
        with StatusBar():
            yield Text(f"{words} words")
            yield Text(f"{chars} characters")
            yield Text(f"{minutes} min read")


@docs("blocks", "NoteHeader")
def note_header_page(s):
    yield page(
        "NoteHeader",
        "The top of a note page: a cover, a big emoji icon and a title you edit in place. The children go under the "
        "title, usually `Properties`. It is not `PageHeader`, the title bar of an app page.",
        demo(
            header_editable,
            "Editable",
            'Every handler makes one part editable. Hover or focus the cover for "Change cover" and "Remove"; '
            'the click calls `on_cover(state, "change" or "remove")` and the app does the rest.',
            width=48,
        ),
        demo(header_read_only, "Read only", "With no handlers it only shows the page.", width=48),
        demo(header_bare, "Without icon and cover", 'An "Add icon" button stands in for the icon.', width=48),
        demo(
            header_aligned,
            "Aligned with the editor",
            "`inset` on the header and `gutter` on the editor are the same length, so the title lines up with the "
            "text of the blocks. Both also read the CSS variable `--blocks-gutter` from a container.",
            width=48,
        ),
        demo(
            note_page,
            "Note page",
            "A header with properties, the editor and a status bar that counts the words as you write.",
            width=48,
        ),
        props={
            "title": "The page title, up to 200 characters.",
            "children": "Nodes under the title (`Properties`).",
            "icon": "An emoji of `EmojiPicker`.",
            "cover": "Image address, checked like the `src` of `Image`.",
            "on_title": "Handler `(state, text)`; the title becomes an input.",
            "on_icon": "Handler `(state, emoji)`; the icon opens an `EmojiPicker`.",
            "placeholder": 'Title shown while it is empty (default "Untitled" from the catalogue).',
            "inset": "Left padding, a CSS length, to line up with a `BlockEditor` that has the same `gutter`.",
            "on_cover": 'Handler `(state, action)` with `"change"` or `"remove"`; the cover shows two buttons.',
        },
    )
