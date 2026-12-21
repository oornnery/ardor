"""`MarkdownEditor`: the Markdown source in a textarea with live styling, and a rendered preview made in Python."""

from __future__ import annotations

from typing import Any, Literal

from ..icons import icon_svg
from ..l10n import pick
from ..tree import Node, bind
from ._validate import Handler, _clean_handler
from .form import _debounce
from .groups import _css_length
from .markdown import render_markdown

__all__ = ["MAX_MARKDOWN", "MODES", "MarkdownEditor"]
MAX_MARKDOWN = 200_000  # characters of the text
MODES = ("live", "source", "split", "preview")
PREVIEW_MODES = ("split", "preview")
type Mode = Literal["live", "source", "split", "preview"]
# toolbar icons (Lucide), drawn by the page
_ICONS = {
    "bold": "bold",
    "italic": "italic",
    "strike": "strikethrough",
    "code": "code",
    "link": "link",
    "heading": "heading",
    "bullet": "list",
    "number": "list-ordered",
    "task": "list-todo",
    "quote": "quote",
    "codeblock": "square-code",
}


def clean_markdown(data: Any) -> str:
    """The text if it is a string of up to `MAX_MARKDOWN` characters; `ValueError` otherwise."""
    if not isinstance(data, str):
        raise ValueError("text expected")
    if len(data) > MAX_MARKDOWN:
        raise ValueError(f"Markdown text is limited to {MAX_MARKDOWN} characters")
    return data


def check_mode(data: Any) -> str:
    """`data` if it is one of `MODES`; `ValueError` otherwise."""
    if data not in MODES:
        raise ValueError(f"mode must be one of {', '.join(MODES)}")
    return data


class MarkdownEditor(Node):
    """Markdown source editor with a live preview: `MarkdownEditor(Notes.text, mode="split")`.

    The text in the state is the source of truth. `mode` is `"live"` (the text drawn as it will look, like a note
    app: headings, bold, italic, strike, code, links, lists with bullets, task boxes, quotes, code blocks and rules;
    the Markdown markers are hidden and show again on the line with the caret or in the selection, where you edit the
    raw text), `"source"` (the source with syntax colours),
    `"split"` (source and rendered preview side by side, with a divider) or `"preview"` (only the rendered text).
    Both accept a field. The text goes to Python `debounce` ms after typing stops (up to `MAX_MARKDOWN` characters;
    longer is refused); `on_change(state, text)` replaces the field write. `on_mode(state, mode)` gets a mode
    chosen in the toolbar; with neither a field nor a handler the mode stays in the page.

    The toolbar has bold, italic, strike, code, link, heading, lists, task, quote and code block; Ctrl+B, Ctrl+I,
    Ctrl+E and Ctrl+K do the first, fourth and fifth; Tab and Shift+Tab indent list items; Enter continues a list,
    task or quote (and ends it on an empty item); a URL pasted over selected text makes a link. In the live view a
    click on a task box, or Ctrl+Enter on its line, checks it; Ctrl+Z, Ctrl+Shift+Z and Ctrl+Y undo and redo (the
    history is lost when `target` changes from Python or the view changes). `readonly` shows the text with no edit
    and no change event. `height` is px or a CSS length (default 24rem).
    """

    kind = "md-editor"

    def __init__(
        self,
        target: Any = "",
        *,
        mode: Any = "live",
        on_change: Handler | None = None,
        on_mode: Handler | None = None,
        placeholder: str | None = None,
        height: float | str | None = None,
        toolbar: bool = True,
        readonly: bool = False,
        label: str | None = None,
        debounce: int = 300,
        **props: Any,
    ) -> None:
        text, setter = bind(target, kind="MarkdownEditor")
        shown, mode_setter = bind(mode, kind="MarkdownEditor")
        text, shown = clean_markdown(text), check_mode(shown)
        # without a mode handler the page may switch to the preview by itself, so it always gets the HTML
        wants_html = shown in PREVIEW_MODES or not (on_mode or mode_setter)
        super().__init__(
            value=text,
            mode=shown,
            html=render_markdown(text, ids=True) if wants_html else "",
            placeholder=placeholder,
            height=_css_length(height, "MarkdownEditor: height"),
            toolbar=bool(toolbar),
            readonly=bool(readonly),
            label=pick(label, "md.label"),
            debounce=_debounce(debounce),
            icons={name: icon_svg(icon) for name, icon in _ICONS.items()},
            **props,
        )
        if not readonly:
            self.on("change", on_change or _clean_handler(clean_markdown, setter), clean=clean_markdown)
        self.on("mode", on_mode or _clean_handler(check_mode, mode_setter), clean=check_mode)
