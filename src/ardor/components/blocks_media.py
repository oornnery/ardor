"""`BlockEditor` blocks that point at something (image, file, audio, video, pdf, bookmark): what their fields may hold.

The document holds addresses, never bytes. An image `src` is checked like `Image`. For `file`, `pdf`, `audio` and
`video` it is a path, a `file:` address or an outbound http(s) address (never `data:`); a `bookmark` only takes http
and https. What a page may add on its own is narrower, see `blocks_wire.py`.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from contextlib import suppress
from typing import TYPE_CHECKING
from urllib.parse import unquote, urlsplit

from ..effects import media_url
from ..transport.web import MAX_BODY
from .content import _image_src

if TYPE_CHECKING:
    from .blocks_model import Block

BODY_SPARE = 8_000  # bytes of a change besides its id list and its blocks: the event envelope and other fields
# One image `src` the page sends must fit in a web request (`MAX_BODY`) next to the longest id list a document has.
MAX_SRC = MAX_BODY - 2_000 * 68 - BODY_SPARE  # characters of an image `src` the page sends (a base64 `data:` URL)
MAX_IMAGE_BYTES = (MAX_SRC - 100) * 3 // 4  # bytes of a pasted or dropped image (about 640 KB), before the base64
MAX_HELD_SRC = 1_000_000 * 4 // 3 + 100  # characters of an image `src` the app may hold (older documents, bigger)
MAX_MEDIA_SRC = 2048  # characters of the address or path of a file, audio, video, pdf or bookmark
MAX_NAME = 255  # characters of the name of a file or the title of a bookmark
MAX_DESCRIPTION = 500  # characters of the description of a bookmark
PLAYED = ("pdf", "audio", "video")  # blocks the page loads (a viewer or a player), not only shows
MAX_FILE_SIZE = 2**50  # bytes a file block may say it has
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def media_src(src: str, who: str) -> str:
    """The address of a file, pdf, audio or video: like an image, without `data:`."""
    if src.strip().lower().startswith("data:"):
        raise ValueError(f"{who}: a `data:` address is only for images; the document holds no bytes")
    return _image_src(src, who)


def web_src(src: str, who: str) -> str:
    """The address of a bookmark: http or https, outbound."""
    if urlsplit(src.strip()).scheme.lower() not in ("http", "https"):
        raise ValueError(f"{who}: a bookmark takes an http or https address, got {src!r:.60}")
    return _image_src(src, who)


def _line(block: Block, field: str, limit: int) -> None:
    value = getattr(block, field)
    if not isinstance(value, str) or len(value) > limit or _CONTROL.search(value):
        raise ValueError(f"invalid {block.type} `{field}` (one line of at most {limit} characters)")


def check_media(b: Block) -> None:
    """Raise ValueError for a field of `b` that does not fit its type."""
    _line(b, "src", MAX_HELD_SRC if b.type == "image" else MAX_MEDIA_SRC)
    _line(b, "image", MAX_HELD_SRC)
    _line(b, "name", MAX_NAME)
    _line(b, "description", MAX_DESCRIPTION)
    if isinstance(b.size, bool) or not isinstance(b.size, int) or not 0 <= b.size <= MAX_FILE_SIZE:
        raise ValueError(f"`size` is a number of bytes from 0 to {MAX_FILE_SIZE}")
    if b.src:
        check = {"image": _image_src, "bookmark": web_src}.get(b.type, media_src)
        check(b.src, "BlockEditor")
    if b.image:
        _image_src(b.image, "BlockEditor")


def media_urls(blocks: Iterable[Block]) -> dict[str, str]:
    """The URL the page loads for each pdf, audio or video block whose `src` is a local file inside `App(media=[...])`.
    Any other (a web address, a file outside those folders, a missing one, or no app around) gets none: the page then
    uses `src` as it is."""
    out = {}
    for b in blocks:
        src = b.src.strip()
        if b.type not in PLAYED or not src or src.lower().startswith(("http://", "https://")):
            continue
        with suppress(ValueError, RuntimeError):
            out[b.id] = str(media_url(unquote(urlsplit(src).path) if src.lower().startswith("file:") else src))
    return out
