"""The PdfView page."""

from __future__ import annotations

from ardor import Button, Column, Input, PdfView, Row, Select, Text

from ...components import demo, page
from ...registry import docs
from .pdf_state import SAMPLE_PDF, ZOOMS, PdfState

BOX = "22rem"


def pdf_reader(s):
    p = s.pdf
    with Row(gap=3, align="center", wrap=True):
        yield Select(PdfState.zoom, ZOOMS, label="Zoom", size="sm")
        yield Text(f"Page {p.page}, zoom {p.zoom}", muted=True, size="sm")
    yield PdfView(
        SAMPLE_PDF,
        page=p.page,
        on_page=PdfState.set_page,
        zoom=p.zoom,
        on_zoom=PdfState.set_zoom,
        height=BOX,
        key="pdf-reader",
    )


def pdf_highlights(s):
    p = s.pdf
    yield PdfView(
        SAMPLE_PDF,
        on_select=PdfState.select,
        highlights=p.marks,
        on_highlight=PdfState.show_mark,
        height=BOX,
        key="pdf-marks",
        label="Document to highlight",
    )
    with Row(gap=3, align="center", wrap=True):
        yield Button("Add highlight", icon="highlighter", disabled=p.picked is None, on_click=PdfState.add_mark)
        yield Button("Clear", variant="outline", disabled=not p.marks, on_click=PdfState.clear_marks)
        shown = f"Selected: {p.picked.text[:40]}" if p.picked else "Select some text on a page."
        yield Text(shown, muted=True, size="sm")
    with Column(gap=1):
        for mark in p.marks:
            yield Button(
                f"Page {mark.page}: {mark.note}", variant="ghost", size="sm", on_click=PdfState.jump, value=mark.id
            )
    yield Text(p.clicked, muted=True, size="sm")


def pdf_search(s):
    with Row(gap=2, align="end"):
        yield Input(s.pdf.query, label="Find", placeholder="A word", on_submit=PdfState.find_next)
        yield Button("Find next", variant="outline", icon="search", on_click=PdfState.find_next)
    yield PdfView(SAMPLE_PDF, height=BOX, key="pdf-find", toolbar=False, zoom="page", label="Document to search")


@docs("embeds", "PdfView")
def pdf_view_page(s):
    shown = (
        demo(
            pdf_reader,
            "Reader",
            "The pages are drawn as they come near the screen and the text is real text. `page` and `zoom` are "
            "bound: scroll, use the toolbar or Ctrl + and Ctrl - and the state follows; change them in Python and "
            "the view follows.",
            width=40,
        ),
        demo(
            pdf_highlights,
            "Select and highlight",
            "`on_select` gets a `PdfSelection` (page, text and where it is). The button turns it into a "
            "`PdfHighlight`; a click on a mark calls `on_highlight`, and `pdf_goto(key, page, rect)` scrolls to one.",
            width=40,
        ),
        demo(
            pdf_search,
            "Find",
            "`pdf_find(key, text)` goes to the next match over the whole document and marks it. The view here has "
            "no toolbar.",
            width=40,
        ),
    )
    yield page(
        "PdfView",
        "A PDF reader on pdf.js (it ships in the package and loads only when one appears). The file is read by the "
        "page in ranges, not through Python; scripts and links in the PDF do not run.",
        *shown,
        also=("PdfSelection", "PdfSelectionPage", "PdfHighlight", "pdf_goto", "pdf_find"),
        props={
            "src": "A local path inside `App(media=[...])` or an `http(s)` address.",
            "page": "The page in view, from 1. Another number scrolls there.",
            "on_page": "Handler `(state, n)` while the user scrolls, after a short pause.",
            "zoom": "`'width'`, `'page'` or a number from 0.25 to 5 (1 is 100%).",
            "on_zoom": "Handler `(state, zoom)`: what the user chose.",
            "highlights": "`PdfHighlight`s drawn over the pages.",
            "on_select": "Handler `(state, PdfSelection)` when text is selected.",
            "on_highlight": "Handler `(state, id)` on a click on a highlight.",
            "toolbar": "Show page box, zoom and fit buttons.",
            "height": "Box height: `22rem`, `300`... (`32rem` by default).",
            "key": "Names the view for `pdf_goto` and `pdf_find`.",
            "label": "Description for screen readers.",
            "trusted": "Allow an address on an internal network.",
        },
    )
