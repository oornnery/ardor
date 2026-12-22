"""`NoteHeader`: the top of a note page: cover, big emoji icon, editable title and a slot for `Properties`."""

from __future__ import annotations

from typing import Any

from ..l10n import pick, t
from ..tree import Node, Text
from ._validate import Handler
from .content import Heading, Image
from .emoji.emoji import EmojiPicker, check_emoji
from .form import Button, Input
from .groups import _css_length
from .layout import Column, Row

__all__ = ["COVER_ACTIONS", "NoteHeader"]
COVER_ACTIONS = ("change", "remove")  # what `on_cover` receives
MAX_TITLE = 200  # characters of the title


def _cover(src: str, on_cover: Handler | None) -> Node:
    items: list[Node] = [Image(src, alt=t("note.cover"), fit="cover")]
    if on_cover:
        buttons = [
            Button(label, size="sm", variant="secondary", icon=icon).on("click", on_cover, action)
            for label, icon, action in ((t("note.change_cover"), "image", "change"), (t("note.remove"), "x", "remove"))
        ]
        items.append(Row(*buttons, gap=1, cls="ui-note-cover-actions"))
    return Column(*items, gap=0, cls="ui-note-cover")


def _icon(icon: str | None, on_icon: Handler | None) -> Node | None:
    if on_icon:
        if icon:
            return EmojiPicker(icon, on_pick=on_icon, variant="ghost", size="lg", cls="ui-note-icon")
        return EmojiPicker(
            "", on_pick=on_icon, trigger_text=t("note.add_icon"), trigger_icon="smile", variant="ghost", size="sm"
        )
    return Text(icon, cls="ui-note-icon") if icon else None


class NoteHeader(Column):
    """Top of a note page: `NoteHeader("Trip plan", Properties(...), icon="🌍", cover=URL, on_title=Note.rename)`.

    The children go under the title (usually `Properties`). `cover` is an image address, checked like `Image`'s
    `src`. `icon` is an emoji of `EmojiPicker`. The title is a text up to 200 characters.

    Each handler turns one part editable; without it the part is only shown:

    - `on_title(state, text)`: the title is an input.
    - `on_icon(state, emoji)`: the icon opens an `EmojiPicker` (with no icon yet, an "Add icon" button does).
    - `on_cover(state, action)`: "Change cover" and "Remove" buttons appear on the cover while the pointer is over it
      or the keyboard is in it; `action` is `"change"` or `"remove"` and the app does it (a file dialog, say).

    `placeholder` is the title shown while it is empty (default: "Untitled" from the catalogue, `note.untitled`).
    `inset` (px, or a CSS length like `"3.25rem"`) pads the icon, title and children from the left so they line up
    with the text of a `BlockEditor` placed under the header: use its `gutter`, or leave `inset` out and set the
    CSS variable `--blocks-gutter` on a container of both (`css={"--blocks-gutter": "2rem"}`), which they both read.

    This is not `PageHeader`, the title bar with actions of an app page.
    """

    def __init__(
        self,
        title: str,
        *children: Any,
        icon: str | None = None,
        cover: str | None = None,
        on_title: Handler | None = None,
        on_icon: Handler | None = None,
        on_cover: Handler | None = None,
        placeholder: str | None = None,
        inset: float | str | None = None,
        **props: Any,
    ) -> None:
        if not isinstance(title, str) or len(title) > MAX_TITLE:
            raise ValueError(f"NoteHeader: the title is a text up to {MAX_TITLE} characters")
        if icon:
            check_emoji(icon)
        untitled = pick(placeholder, "note.untitled")
        if inset is not None:  # lines the title up with the text of a `BlockEditor` (its `gutter`)
            props["css"] = {**props.get("css", {}), "--note-inset": _css_length(inset, "NoteHeader: inset")}
        name: Node = (
            Input(
                title,
                on_change=on_title,
                placeholder=untitled,
                max_length=MAX_TITLE,
                debounce=400,
                cls="ui-note-title",
            )
            if on_title
            else Heading(title or untitled, level=1, cls="ui-note-title")
        )
        body = Column(_icon(icon, on_icon), name, *children, gap=2, cls="ui-note-body")
        super().__init__(
            *(c for c in (_cover(cover, on_cover) if cover else None, body) if c),
            gap=0,
            cls="ui-note-header" + (" ui-note-covered" if cover else ""),
            **props,
        )
