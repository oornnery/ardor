"""The EmojiPicker page."""

from __future__ import annotations

from ardor import EmojiPicker, Text

from ...components import demo, page
from ...registry import docs
from .note.state import NoteState


def emoji_basic(s):
    yield EmojiPicker(s.note.emoji, on_pick=NoteState.pick_emoji, recent=s.note.recent, key="emoji")
    yield Text(
        f"Picked: {s.note.emoji or 'nothing yet'}. Recent: {' '.join(s.note.recent) or 'none'}", muted=True, size="sm"
    )


def emoji_field(s):
    yield EmojiPicker(s.note.chosen, trigger_text="Choose")
    yield Text(f"The field holds: {s.note.chosen.value or 'nothing'}", muted=True, size="sm")


def emoji_small(s):
    yield EmojiPicker(s.note.emoji, on_pick=NoteState.pick_emoji, variant="ghost", size="sm", key="emoji-small")


@docs("blocks", "EmojiPicker")
def emoji_picker_page(s):
    yield page(
        "EmojiPicker",
        "A popover to pick an emoji: a search over the names, a tab per category and a grid. Arrows move in the grid, "
        "Enter picks, Esc closes. About 400 common emoji; a value outside that set is refused.",
        demo(
            emoji_basic,
            "With a handler",
            "`on_pick` runs on each pick. Picked emoji go to the first tab through `recent`.",
        ),
        demo(emoji_field, "Bound to a field", "Pass a `Field` and a pick writes it, with no handler."),
        demo(emoji_small, "Ghost, small", "The trigger takes the `variant` and `size` of `Popover`."),
        props={
            "target": "The current emoji: a field (written on a pick) or a value. Empty shows `trigger_text`.",
            "on_pick": "Handler `(state, emoji)`, in place of writing the field.",
            "recent": 'Up to 24 emoji for the first tab, "Recent".',
            "trigger_text": "Text of the trigger while no emoji is picked.",
            "variant": "Look of the trigger button, as in `Button`.",
            "size": "Size of the trigger button.",
        },
    )
