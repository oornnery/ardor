"""The MarkdownEditor page."""

from __future__ import annotations

from ardor import Badge, MarkdownEditor, Outline, Row, Text, markdown_outline, text_stats
from ardor.components.md_editor import MAX_MARKDOWN

from ...components import demo, page
from ...registry import docs
from .md_samples import PREVIEW_TEXT
from .md_state import MarkdownState

HEIGHT = "22rem"


def editor_live(s):
    yield MarkdownEditor(MarkdownState.live, on_mode=MarkdownState.picked, height=HEIGHT, placeholder="Write here…")
    yield Text(f"Last view picked: {s.markdown.last_mode or 'none'}", muted=True, size="sm")


def editor_source(s):
    yield MarkdownEditor(MarkdownState.source, mode="source", height="14rem")


def editor_split(s):
    words, characters, minutes = text_stats(s.markdown.notes)
    with Row(gap=2, align="center"):
        yield Badge(f"{words} words", tone="secondary")
        yield Badge(f"{characters} characters", tone="secondary")
        yield Badge(f"{minutes} min read", tone="secondary")
    with Row(gap=6, align="start"):
        yield Outline(markdown_outline(s.markdown.notes), target="notes", width="12rem")
        yield MarkdownEditor(MarkdownState.notes, mode=MarkdownState.notes_mode, height=HEIGHT, key="notes", grow=True)


def editor_readonly():
    yield MarkdownEditor(PREVIEW_TEXT, mode="preview", readonly=True, toolbar=False, height="12rem")


@docs("blocks", "MarkdownEditor")
def markdown_editor(s):
    yield page(
        "MarkdownEditor",
        "Markdown source with a live preview. The text is the state; the views are `live`, `source`, `split` and "
        "`preview`. Select text and press Ctrl+B, Ctrl+I, Ctrl+E or Ctrl+K, or use the toolbar.",
        demo(
            editor_live,
            "Live",
            "The text as it will look. The markers hide, except on the line with the caret or in the selection. "
            "Click a task box or press Ctrl+Enter to check it.",
            width=44,
        ),
        demo(editor_source, "Source", "Syntax colours only.", width=44),
        demo(
            editor_split,
            "Split",
            "Source and rendered text side by side. `text_stats` counts the words and `markdown_outline` lists "
            "the headings for an `Outline`.",
            width=60,
        ),
        demo(editor_readonly, "Read only", "A rendered text with no toolbar and no edit.", width=44),
        props={
            "target": f"The Markdown text: a field, or a plain string. Up to {MAX_MARKDOWN:,} characters.",
            "mode": '`"live"`, `"source"`, `"split"` or `"preview"`. Accepts a field.',
            "on_change": "Handler `(state, text)` with the checked text, replacing the field write.",
            "on_mode": "Handler `(state, mode)` for a view picked in the toolbar.",
            "placeholder": "Text shown while the editor is empty.",
            "height": "Height in px or a CSS length such as `22rem`.",
            "toolbar": "Show the toolbar with the formatting buttons and the views.",
            "readonly": "Show the text with no edit and no change event.",
            "label": "Accessible name of the editor.",
            "debounce": "Milliseconds to wait after typing before the text goes to Python.",
        },
    )
