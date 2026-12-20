"""The TextArea page."""

from __future__ import annotations

from ardor import Text, TextArea

from ...components import demo, page
from ...registry import docs

BIO_LIMIT = 120


def textarea_basic(s):
    yield TextArea(s.inputs.notes, label="Notes", placeholder="Write here...", rows=4)
    words = len(s.inputs.notes.value.split())
    yield Text(f"{words} words, {len(s.inputs.notes.value)} characters", muted=True, size="sm")


def textarea_limit(s):
    size = len(s.inputs.bio.value)
    yield TextArea(
        s.inputs.bio,
        label="Bio",
        description=f"{size} of {BIO_LIMIT} characters",
        error="Over the limit." if size > BIO_LIMIT else None,
        rows=3,
    )


def textarea_grow(s):
    yield TextArea("This box grows with the text. Write more lines.", label="Grows by itself", auto_grow=True, rows=2)


def textarea_disabled(s):
    yield TextArea("Read-only for now.", label="Comment", disabled=True, rows=2)


@docs("inputs", "TextArea")
def textarea(s):
    yield page(
        "TextArea",
        "Multi-line text. Works like `Input`, with `rows` and `auto_grow`.",
        demo(textarea_basic, "Default", width=26),
        demo(
            textarea_limit,
            "Counter and error",
            "Count the characters in the view and show them in `description`.",
            width=26,
        ),
        demo(textarea_grow, "Grows with the text", width=26),
        demo(textarea_disabled, "Disabled", width=26),
        props={
            "target": "A `Field` of the state.",
            "label": "Label above the field.",
            "placeholder": "Supporting text.",
            "description": "Hint below the field.",
            "error": "Error message.",
            "rows": "Visible rows.",
            "auto_grow": "Grows with the text.",
            "debounce": "Milliseconds to wait before sending the text.",
            "disabled": "Turns the field off.",
        },
    )
