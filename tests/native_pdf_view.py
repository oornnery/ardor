"""Native scenario for `PdfView`: pdf.js in the real window, the bridge and Python together (see native_driver)."""

from __future__ import annotations

import tempfile
import time
from pathlib import Path
from typing import Any

from ardor import (
    App,
    Button,
    PdfHighlight,
    PdfSelection,
    PdfView,
    State,
    Text,
    pdf_find,
    pdf_goto,
)
from ardor.showcase.data.pdf import make_pdf, sample_pages

FOLDER = Path(tempfile.mkdtemp(prefix="ardor-pdf-"))
LONG_PAGES = 60
WAIT_S = 20.0
(FOLDER / "ok.pdf").write_bytes(make_pdf(sample_pages()))
(FOLDER / "long.pdf").write_bytes(make_pdf([[f"Long page {i}"] for i in range(1, LONG_PAGES + 1)]))
(FOLDER / "bad.pdf").write_bytes(b"this is not a PDF file at all")
HIGHLIGHT = PdfHighlight("mark", 1, ((72.0, 100.0, 120.0, 20.0),), color="green", note="a note")
POINTS = {"x": 100, "y": 110}  # a point inside the highlight, in points from the page's top left


class Reader(State):
    src: str = str(FOLDER / "ok.pdf")
    page: int = 1
    zoom: str | float = "width"
    picked: str = ""
    clicked: str = ""
    hits: int = 0
    spans: str = ""
    marked: bool = False
    pages_seen: int = 0

    def moved(self, n: int) -> None:
        self.page = n
        self.pages_seen += 1

    def zoomed(self, zoom: str | float) -> None:
        self.zoom = zoom

    def select(self, selection: PdfSelection) -> None:
        self.picked = f"{selection.page}|{selection.text}|{len(selection.rects)}"
        self.spans = ",".join(str(item.page) for item in selection.pages)

    def hit(self, mark_id: str) -> None:
        self.clicked = mark_id
        self.hits += 1

    def go(self) -> None:
        pdf_goto("pdf", 3)

    def find(self) -> None:
        pdf_find("pdf", "LAST")

    def mark(self) -> None:
        self.marked = True

    def open(self, name: str) -> None:
        self.src = str(FOLDER / name)

    def zoom_to(self, zoom: float) -> None:
        self.zoom = zoom


def reader_view(s: Reader):
    yield Button("go", on_click=Reader.go, key="go")
    yield Button("find", on_click=Reader.find, key="find")
    yield Button("mark", on_click=Reader.mark, key="mark")
    yield Button("two", on_click=Reader.zoom_to, value=2.0, key="two")
    for name in ("ok", "long", "bad", "gone"):
        yield Button(name, on_click=Reader.open, value=f"{name}.pdf", key=name)
    yield Text(str(s.page), key="page")
    yield Text(str(s.zoom), key="zoom")
    yield Text(s.picked, key="picked")
    yield Text(s.clicked, key="clicked")
    yield Text(str(s.hits), key="hits")
    yield Text(s.spans, key="spans")
    yield PdfView(
        s.src,
        page=s.page,
        on_page=Reader.moved,
        zoom=s.zoom,
        on_zoom=Reader.zoomed,
        highlights=(HIGHLIGHT,) if s.marked else (),
        on_select=Reader.select,
        on_highlight=Reader.hit,
        key="pdf",
        height="24rem",
    )


def pdf_view_app() -> App[Any]:
    return App(Reader(), reader_view, media=[FOLDER])


VIEW = "document.querySelector('[data-key=pdf]')"
SCALE = f"parseFloat(getComputedStyle({VIEW}.querySelector('.ui-pdf-scroll')).getPropertyValue('--total-scale-factor'))"
FIRST = f"{VIEW}.querySelector('.ui-pdf-page')"
DRAWN = f"[...{VIEW}.querySelectorAll('canvas')]"
INKED = (  # a canvas where some pixel is dark: the text was drawn
    "(c => { const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;"
    " for (let i = 0; i < d.length; i += 4) if (d[i] < 128) return true; return false; })"
)


def wait(page: Any, condition: str) -> Any:
    """`page.until` with room for a busy machine: pdf.js draws in a worker."""
    return page.until(condition, WAIT_S)


def text_of(key: str) -> str:
    return f"document.querySelector('[data-key={key}]').textContent"


def pdf_view(page: Any) -> dict[str, Any]:
    """Pages draw with ink, the count and the toolbar are right, `pdf_goto` scrolls and `on_page` follows, a selection
    reports its page and text, a highlight is where it was put and answers a click, zoom changes the canvas, a long
    document keeps only a few canvases, and a damaged or missing file shows a message."""
    wait(page, f"{DRAWN}.length > 0 && {DRAWN}.every({INKED}) && {VIEW}.querySelector('.ui-pdf-text span')")
    assert page.js(f"{VIEW}.querySelectorAll('.ui-pdf-page').length") == 3
    wait(page, f"{VIEW}.querySelector('.ui-pdf-total').textContent === '/ 3'")
    width = page.js(f"{VIEW}.querySelector('canvas').width")
    # selection: the words of the first page
    wait(page, f"[...{VIEW}.querySelectorAll('.ui-pdf-text span')].some(s => s.textContent.includes('quick'))")
    spans = f"[...{VIEW}.querySelectorAll('.ui-pdf-text span')]"
    page.js(
        f"(() => {{ const span = {spans}.find(s => s.textContent.includes('quick'));"
        " const r = document.createRange(); r.selectNodeContents(span); getSelection().removeAllRanges();"
        " getSelection().addRange(r); })()"
    )
    wait(page, f"{text_of('picked')}.startsWith('1|The quick brown fox')")
    assert page.js(text_of("picked")).endswith("|1"), page.js(text_of("picked"))
    page.js("getSelection().removeAllRanges()")
    # highlight: drawn where it was put, and a click on it reaches Python
    page.click("[data-key=mark]")
    wait(page, f"{VIEW}.querySelectorAll('.ui-pdf-mark').length === 1")
    where = page.js(
        f"(() => {{ const m = {VIEW}.querySelector('.ui-pdf-mark').getBoundingClientRect();"
        f" const p = {FIRST}.getBoundingClientRect(); const k = {SCALE};"
        " return {x: (m.left - p.left) / k, y: (m.top - p.top) / k, w: m.width / k, h: m.height / k}; })()"
    )
    assert all(abs(where[k] - v) < 1 for k, v in {"x": 72, "y": 100, "w": 120, "h": 20}.items()), where
    page.js(
        f"(() => {{ const p = {FIRST}; const r = p.getBoundingClientRect(); const k = {SCALE};"
        f" const at = {{clientX: r.left + {POINTS['x']} * k, clientY: r.top + {POINTS['y']} * k, bubbles: true}};"
        " p.dispatchEvent(new MouseEvent('click', at)); })()"
    )
    wait(page, f"{text_of('clicked')} === 'mark'")
    # the same highlight by keyboard: a button in the Tab order, named by page and note, Enter and Space press it
    mark = f"{VIEW}.querySelector('.ui-pdf-mark')"
    assert page.js(f"{mark}.getAttribute('role') + '|' + {mark}.tabIndex") == "button|0"
    assert page.js(f"{mark}.getAttribute('aria-label')") == "Highlight, page 1: a note"
    for key, hits in (("Enter", 2), (" ", 3)):
        page.js(f"{mark}.focus(); {mark}.dispatchEvent(new KeyboardEvent('keydown', {{key: {key!r}, bubbles: true}}))")
        wait(page, f"{text_of('hits')} === '{hits}'")
    assert page.js(f"getComputedStyle({mark}).pointerEvents") == "none", "text under a highlight must stay selectable"
    # goto: scrolls, the toolbar and Python follow
    page.click("[data-key=go]")
    wait(page, f"{VIEW}.querySelector('.ui-pdf-scroll').scrollTop > 100")
    wait(page, f"{text_of('page')} === '3'")
    assert page.js(f"{VIEW}.querySelector('.ui-pdf-page-input').value") == "3"
    # a selection from page 2 into page 3 reports both pages
    for n in (2, 3):
        wait(page, f"{VIEW}.querySelector('.ui-pdf-page[data-page=\"{n}\"] .ui-pdf-text span')")
    page.js(
        f"(() => {{ const at = (n) => {VIEW}.querySelector('.ui-pdf-page[data-page=\"' + n + '\"] .ui-pdf-text span');"
        " const r = document.createRange(); r.setStart(at(2).firstChild, 0); r.setEnd(at(3).firstChild, 1);"
        " getSelection().removeAllRanges(); getSelection().addRange(r); })()"
    )
    wait(page, f"{text_of('spans')} === '2,3'")
    page.js("getSelection().removeAllRanges()")
    # zoom: a prop, then the toolbar
    page.click("[data-key=two]")
    wait(page, f"{VIEW}.querySelector('.ui-pdf-zoom').textContent === '200%'")
    wait(page, f"{VIEW}.querySelector('canvas').width > {width}")
    page.js(f"{VIEW}.querySelector('[aria-label=\"Zoom out\"]').click()")
    wait(page, f"{text_of('zoom')} === '1.5'")
    page.js(f"{VIEW}.querySelector('[aria-label=\"Fit width\"]').click()")
    wait(page, f"{text_of('zoom')} === 'width'")
    # find: the match is on the last page
    page.click("[data-key=find]")
    wait(page, f"{text_of('page')} === '3'")
    wait(page, "CSS.highlights && CSS.highlights.has('ardor-pdf-find')")
    # a long document keeps few canvases and lets the first pages go
    page.click("[data-key=long]")
    wait(page, f"{VIEW}.querySelectorAll('.ui-pdf-page').length === {LONG_PAGES}")
    wait(page, f"{DRAWN}.length > 0")
    # the scroll is retried: the pages are still getting their height when the first one is drawn
    wait(page, f"({VIEW}.querySelector('.ui-pdf-scroll').scrollTop = 1e9, {text_of('page')} === '{LONG_PAGES}')")
    wait(page, f"{VIEW}.querySelector('.ui-pdf-page[data-page=\"1\"]').children.length === 0")
    canvases = page.js(f"{DRAWN}.length")
    assert 0 < canvases <= 6, f"{canvases} canvases drawn at the end of a {LONG_PAGES}-page document"
    # a damaged and a missing file say so
    page.click("[data-key=bad]")
    wait(page, f"{VIEW}.querySelector('.ui-pdf-error')?.textContent.includes('not a valid PDF')")
    page.click("[data-key=gone]")
    wait(page, f"{VIEW}.querySelector('.ui-pdf-error')?.textContent.includes('not found')")
    time.sleep(0.1)
    return {"canvases_at_end": canvases}
