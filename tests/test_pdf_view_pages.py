"""`PdfSelection.pages`: a selection that spans pages reports the rects of each one; `page`/`rects` stay the first's."""

from __future__ import annotations

import pytest

from ardor import App, PdfSelection, PdfSelectionPage, PdfView, State
from ardor.components.pdf_view import SELECTION_PAGES_MAX, _clean_select
from ardor.showcase.data.pdf import make_pdf, sample_pages
from ardor.testing import Tester

RECT = (1, 2, 3, 4)


def test_a_selection_on_one_page_lists_that_page():
    sel = PdfSelection(2, "hi", [RECT])
    assert sel.pages == (PdfSelectionPage(2, ((1.0, 2.0, 3.0, 4.0),)),)


def test_a_selection_across_pages_keeps_the_first_page_in_page_and_rects():
    data = {
        "page": 3,
        "text": "end of three and start of four",
        "rects": [RECT],
        "pages": [{"page": 3, "rects": [RECT]}, {"page": 4, "rects": [(5, 6, 7, 8)]}],
    }
    sel = _clean_select(data)
    assert (sel.page, sel.rects) == (3, ((1.0, 2.0, 3.0, 4.0),))
    assert [(item.page, item.rects) for item in sel.pages] == [
        (3, ((1.0, 2.0, 3.0, 4.0),)),
        (4, ((5.0, 6.0, 7.0, 8.0),)),
    ]


@pytest.mark.parametrize(
    "pages",
    [
        "abc",
        [1],
        [{"page": 0, "rects": []}],
        [{"page": 2, "rects": [(0, 0, -1, 1)]}],
        [{"page": 2, "rects": "x"}],
    ],
)
def test_a_selection_with_bad_pages_is_refused(pages):
    with pytest.raises(ValueError, match="Pdf"):
        _clean_select({"page": 1, "text": "x", "pages": pages})


def test_pages_past_the_limit_are_cut_and_a_hand_made_selection_refuses_them():
    many = [{"page": 2, "rects": []}] * (SELECTION_PAGES_MAX + 5)
    assert len(_clean_select({"page": 1, "text": "x", "pages": many}).pages) == SELECTION_PAGES_MAX
    with pytest.raises(ValueError, match="PdfSelection"):
        PdfSelection(1, "x", pages=[PdfSelectionPage(2)] * (SELECTION_PAGES_MAX + 1))


def test_the_handler_gets_every_page_of_the_selection(tmp_path):
    (tmp_path / "a.pdf").write_bytes(make_pdf(sample_pages()))

    class Reader(State):
        got: PdfSelection | None = None

        def select(self, selection: PdfSelection) -> None:
            self.got = selection

    def view(s: Reader):
        yield PdfView(tmp_path / "a.pdf", on_select=Reader.select, key="pdf")

    tester = Tester(App(Reader(), view, media=[tmp_path]))
    tester.send("pdf", "select", {"page": 1, "text": "x", "rects": [], "pages": [{"page": 1}, {"page": 2}]})
    got = tester.state.got
    assert got is not None
    assert [item.page for item in got.pages] == [1, 2]
