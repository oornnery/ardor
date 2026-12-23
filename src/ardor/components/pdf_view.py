"""`PdfView`: a PDF reader on pdf.js, bundled in the package (`libs/pdfjs/`) and loaded when one shows.

The page fetches the bytes itself (a local file through the media route, with byte ranges); Python only sends the
address, the page and the zoom, and gets back the page, the zoom, the selected text and the clicks on highlights.
"""

from __future__ import annotations

import math
import os
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from urllib.request import url2pathname

from ..effects.effects import media_url
from ..effects.page import PAGE_KEY_MAX, send
from ..icons import icon_svg
from ..l10n import pick
from ..media import Url
from ..tree import Node
from ._validate import Handler
from .content import _inside_host
from .groups import _css_length

__all__ = [
    "COLORS",
    "PAGES_MAX",
    "PdfHighlight",
    "PdfSelection",
    "PdfSelectionPage",
    "PdfView",
    "pdf_find",
    "pdf_goto",
]
PAGES_MAX = 100_000
SRC_MAX = 2048  # characters of the address or path
SELECTED_MAX = 10_000  # characters of `PdfSelection.text`
RECTS_MAX = 200  # rectangles of one selection or highlight, per page
SELECTION_PAGES_MAX = 50  # pages one selection reports
HIGHLIGHTS_MAX = 1_000  # the view draws the first ones
NOTE_MAX = 500
ID_MAX = 64
SEARCH_MAX = 200
COORD_MAX = 1_000_000.0  # points; far beyond any page
ZOOM_RANGE = (0.25, 5.0)
ZOOM_MODES = ("width", "page")
COLORS = ("yellow", "green", "blue", "red")  # theme tones: `--warning`, `--success`, `--info`, `--destructive`
_HEX = re.compile(r"#[0-9a-fA-F]{6}")
_ICONS = {
    "prev": "chevron-up",
    "next": "chevron-down",
    "out": "zoom-out",
    "in": "zoom-in",
    "width": "move-horizontal",
    "fit": "maximize",
    "error": "file-x",
}
type Rect = tuple[float, float, float, float]
type Rects = Sequence[Sequence[float]]  # what a call may pass; what is kept is a tuple of `Rect`


def _page_number(value: Any, who: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= PAGES_MAX:
        raise ValueError(f"{who}: page must be an integer from 1 to {PAGES_MAX}, got {value!r}")
    return value


def _rect(value: Any, who: str) -> Rect:
    """`(x, y, width, height)` in points: finite, within `COORD_MAX`, size not negative."""
    ok = isinstance(value, Sequence) and not isinstance(value, str) and len(value) == 4
    if ok:
        ok = all(not isinstance(n, bool) and isinstance(n, int | float) and math.isfinite(n) for n in value)
    if not ok or any(abs(n) > COORD_MAX for n in value) or value[2] < 0 or value[3] < 0:
        raise ValueError(f"{who}: a rect is four finite numbers (x, y, width, height), size not negative: {value!r}")
    x, y, w, h = value
    return (float(x), float(y), float(w), float(h))


def _rects(value: Any, who: str) -> tuple[Rect, ...]:
    if isinstance(value, str | bytes) or not isinstance(value, Sequence) or len(value) > RECTS_MAX:
        raise ValueError(f"{who}: rects must be a list of up to {RECTS_MAX} rects")
    return tuple(_rect(item, who) for item in value)


def _text(value: Any, what: str, limit: int, who: str) -> str:
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError(f"{who}: {what} must be a text of up to {limit} characters")
    return value


@dataclass(frozen=True, slots=True)
class PdfSelectionPage:
    """The part of a selection on one page: the `page` (from 1) and its `rects`, in the units of `PdfSelection`."""

    page: int
    rects: Rects = ()

    def __post_init__(self) -> None:
        _page_number(self.page, "PdfSelection")
        object.__setattr__(self, "rects", _rects(self.rects, "PdfSelection"))


@dataclass(frozen=True, slots=True)
class PdfSelection:
    """What `on_select` gets: the `page` where the selection starts (from 1), the selected `text` (up to
    `SELECTED_MAX` characters) and its `rects` on that page: `(x, y, width, height)` in points (1/72 inch), origin at
    the top left of the page as displayed, whatever the zoom. A selection that spans pages lists each one drawn in
    `pages` (`PdfSelectionPage(page, rects)`, in order, up to `SELECTION_PAGES_MAX`); `page` and `rects` are those of
    the first."""

    page: int
    text: str
    rects: Rects = ()
    pages: Sequence[PdfSelectionPage] = ()

    def __post_init__(self) -> None:
        _page_number(self.page, "PdfSelection")
        _text(self.text, "text", SELECTED_MAX, "PdfSelection")
        object.__setattr__(self, "rects", _rects(self.rects, "PdfSelection"))
        pages = tuple(self.pages)
        ok = len(pages) <= SELECTION_PAGES_MAX and all(isinstance(item, PdfSelectionPage) for item in pages)
        if not ok:
            raise ValueError(f"PdfSelection: pages must be up to {SELECTION_PAGES_MAX} PdfSelectionPage")
        object.__setattr__(self, "pages", pages or (PdfSelectionPage(self.page, self.rects),))


@dataclass(frozen=True, slots=True)
class PdfHighlight:
    """A mark over the page: `id` names it (`on_highlight` gets it), `rects` are in the units of `PdfSelection`,
    `color` is one of `COLORS` or `#rrggbb`, `note` is a short text shown as a hint over the mark."""

    id: str
    page: int
    rects: Rects
    color: str = "yellow"
    note: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not 0 < len(self.id) <= ID_MAX:
            raise ValueError(f"PdfHighlight: id must be a text of 1 to {ID_MAX} characters")
        _page_number(self.page, "PdfHighlight")
        object.__setattr__(self, "rects", _rects(self.rects, "PdfHighlight"))
        if not isinstance(self.color, str) or not (self.color in COLORS or _HEX.fullmatch(self.color)):
            raise ValueError(f"PdfHighlight: color must be one of {', '.join(COLORS)} or #rrggbb, got {self.color!r}")
        if self.note is not None:
            _text(self.note, "note", NOTE_MAX, "PdfHighlight")

    def to_json(self) -> dict[str, Any]:
        out: dict[str, Any] = {"id": self.id, "page": self.page, "rects": self.rects, "color": self.color}
        return out | ({"note": self.note} if self.note else {})


def _highlights(items: Any) -> list[dict[str, Any]]:
    if isinstance(items, str | bytes) or not isinstance(items, Sequence):
        raise ValueError("PdfView: highlights must be a list or tuple of PdfHighlight")
    if not all(isinstance(item, PdfHighlight) for item in items):
        raise ValueError("PdfView: highlights must hold only PdfHighlight")
    return [item.to_json() for item in items[:HIGHLIGHTS_MAX]]


def _zoom(value: Any, who: str = "PdfView") -> str | float:
    if value in ZOOM_MODES:
        return value
    low, high = ZOOM_RANGE
    if isinstance(value, bool) or not isinstance(value, int | float) or not low <= value <= high:
        raise ValueError(f"{who}: zoom must be 'width', 'page' or a number from {low} to {high}, got {value!r}")
    return float(value)


def _local(path: str) -> str | None:
    """The media URL of a file, or `None` when there is no such file: the view then says so, it does not raise."""
    return str(media_url(path)) if Path(path).expanduser().is_file() else None


def _src(src: Any, trusted: bool, who: str = "PdfView") -> str | None:
    """The address the page loads: an `http(s)` URL (not an internal network without `trusted`), or a local path or
    `file:` URL, which goes through the media route and so must be inside a folder of `App(media=[...])`."""
    if isinstance(src, os.PathLike):
        src = os.fspath(src)
    if isinstance(src, Url):
        return str(src)
    if not isinstance(src, str) or not 0 < len(src.strip()) <= SRC_MAX:
        raise ValueError(f"{who}: src must be a path or an http(s) address of up to {SRC_MAX} characters")
    url = urlsplit(src.strip())
    if url.scheme in ("http", "https"):
        if not url.hostname or (not trusted and _inside_host(url.hostname)):
            raise ValueError(f"{who}: src refused: {src!r} (use trusted=True if the address is yours)")
        return src.strip()
    if url.scheme == "file":
        return _local(url2pathname(url.path))  # `/C:/a.pdf` is `C:\a.pdf` on Windows
    if len(url.scheme) > 1 or src.strip().startswith("//"):  # `C:\...` is a path, `data:` and the rest are not
        raise ValueError(f"{who}: src must be a path, a file: or an http(s) address, got {src!r:.60}")
    return _local(src)


# ---------------------------------------------------------------- events from the page


def _clean_page(data: Any) -> int:
    return _page_number(data, "PdfView")


def _clean_zoom(data: Any) -> str | float:
    if isinstance(data, int | float) and not isinstance(data, bool) and math.isfinite(data):
        data = min(max(data, ZOOM_RANGE[0]), ZOOM_RANGE[1])  # the page rounds; do not refuse a hair outside
    return _zoom(data, "PdfView")


def _clean_select(data: Any) -> PdfSelection:
    if not isinstance(data, dict) or not isinstance(data.get("text"), str):
        raise ValueError("PdfView: selection must be a dict with page, text and rects")
    pages = data.get("pages", ())
    if not isinstance(pages, list | tuple) or not all(isinstance(item, dict) for item in pages):
        raise ValueError("PdfView: selection pages must be a list of dicts with page and rects")
    parts = tuple(PdfSelectionPage(item.get("page"), item.get("rects", ())) for item in pages[:SELECTION_PAGES_MAX])
    return PdfSelection(data.get("page"), data["text"][:SELECTED_MAX], data.get("rects", ()), parts)


def _clean_highlight(data: Any) -> str:
    return _text(data, "id", ID_MAX, "PdfView")


# ---------------------------------------------------------------- effects


def _page_key(key: Any) -> str | int:
    if isinstance(key, bool) or not isinstance(key, (str, int)) or key == "" or len(str(key)) > PAGE_KEY_MAX:
        raise ValueError(f"PdfView: key must be a text or number of up to {PAGE_KEY_MAX} characters, got {key!r}")
    return key


def pdf_goto(key: str | int, page: int, rect: Sequence[float] | None = None) -> None:
    """Scroll the `PdfView(key=...)` to `page` (from 1), or, with `rect` (`(x, y, width, height)` in points, like
    `PdfHighlight.rects`), to put that part in view. Straight to the page, no `State`: only works inside a handler."""
    data: dict[str, Any] = {"page": _page_number(page, "pdf_goto")}
    if rect is not None:
        data["rect"] = _rect(rect, "pdf_goto")
    send(_page_key(key), "goto", data)


def pdf_find(key: str | int, text: str) -> None:
    """Find `text` in the `PdfView(key=...)` (case does not matter): go to the next match after the last one found
    (the first from the top, and again from the top after the last) and mark it. A text that is not found marks
    nothing. Like `pdf_goto`, it works inside a handler."""
    if not isinstance(text, str) or not 0 < len(text) <= SEARCH_MAX:
        raise ValueError(f"pdf_find: text must be 1 to {SEARCH_MAX} characters")
    send(_page_key(key), "find", {"text": text})


class PdfView(Node):
    """A PDF reader on pdf.js: `PdfView("report.pdf", page=PdfState.page, on_page=PdfState.go, key="doc")`.

    - `src`: a local path or `file:` URL, which must be inside a folder of `App(media=[...])` (a file that does not
      exist shows "not found"), or an `http(s)` address (a server that lets the page read it; not an internal
      network unless `trusted=True`). The page loads the bytes itself, in ranges, so a big file is not read whole;
      nothing goes through Python.
    - Pages are drawn when they are close to the screen and released when they are far; the text is real text, so it
      can be selected and copied. The view scrolls without end.
    - `page`: the page in view (from 1). `on_page(state, n)` fires as the user scrolls, after a short pause. Setting
      `page` to another number scrolls there; the same number changes nothing.
    - `zoom`: `"width"` (fit the width), `"page"` (fit a whole page) or a number from 0.25 to 5 (1 is 100%).
      `on_zoom(state, zoom)` gets what the user chose: the same words or a number.
    - `on_select(state, PdfSelection)`: the user selected text (after a short pause); `selection.pages` has the
      rects of each page a selection spans.
    - `highlights`: `PdfHighlight`s drawn over the pages (the first `HIGHLIGHTS_MAX`); `on_highlight(state, id)`
      fires on a click on one.
    - `toolbar`: page box, previous and next, zoom out and in, fit width and fit page. Keys with the view focused:
      PgUp, PgDn, Home, End, arrows, Ctrl + and Ctrl - (Ctrl 0: fit width).
    - `key`: names the view for `pdf_goto` and `pdf_find`. `height`: px or a CSS length (default 32rem).

    A file that is missing, encrypted or damaged shows a message in place of the pages. PDFs are untrusted: scripts
    and forms do not run, links are not drawn, and pdf.js does not evaluate code from the file.
    """

    kind = "pdf-view"

    def __init__(
        self,
        src: str | os.PathLike[str],
        *,
        page: int = 1,
        on_page: Handler | None = None,
        zoom: str | float = "width",
        on_zoom: Handler | None = None,
        highlights: Sequence[PdfHighlight] = (),
        on_select: Handler | None = None,
        on_highlight: Handler | None = None,
        toolbar: bool = True,
        height: float | str | None = None,
        key: str | int | None = None,
        label: str | None = None,
        trusted: bool = False,
        **props: Any,
    ) -> None:
        super().__init__(
            key=None if key is None else _page_key(key),
            src=_src(src, trusted),
            page=_page_number(page, "PdfView"),
            zoom=_zoom(zoom),
            highlights=_highlights(highlights) or None,
            toolbar=bool(toolbar),
            height=_css_length(height, "PdfView: height"),
            label=str(pick(label, "pdf.label")),
            icons={name: icon_svg(icon) for name, icon in _ICONS.items()},
            **props,
        )
        self.on("page", on_page, clean=_clean_page)
        self.on("zoom", on_zoom, clean=_clean_zoom)
        self.on("select", on_select, clean=_clean_select)
        self.on("highlight", on_highlight, clean=_clean_highlight)
