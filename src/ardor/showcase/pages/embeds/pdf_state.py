"""The PdfView demos' state: the page and zoom, the text picked, the highlights and their list."""

from __future__ import annotations

from ardor import Field, PdfHighlight, PdfSelection, State, pdf_find, pdf_goto, toast

from ...data.media import sample_folder

SAMPLE_PDF = str(sample_folder() / "sample.pdf")
ZOOMS = (("width", "Fit width"), ("page", "Fit page"), (0.75, "75%"), (1.0, "100%"), (1.5, "150%"), (2.0, "200%"))
TONES = ("yellow", "green", "blue", "red")
NOTE_CHARS = 60  # characters of the text kept as the note of a highlight


class PdfState(State):
    page: int = 1
    zoom: str | float = "width"
    picked: PdfSelection | None = None
    marks: tuple[PdfHighlight, ...] = ()
    clicked: str = "Click a highlight to see its note."
    query: Field = Field("lazy")

    def set_page(self, n: int) -> None:
        self.page = n

    def set_zoom(self, zoom: str | float) -> None:
        self.zoom = zoom

    def select(self, selection: PdfSelection) -> None:
        self.picked = selection

    def add_mark(self) -> None:
        if self.picked is None:
            return
        n = len(self.marks) + 1
        note = self.picked.text[:NOTE_CHARS]
        mark = PdfHighlight(f"h{n}", self.picked.page, self.picked.rects, TONES[n % len(TONES)], note=note)
        self.marks = (*self.marks, mark)
        self.picked = None

    def clear_marks(self) -> None:
        self.marks = ()
        self.clicked = "Click a highlight to see its note."

    def show_mark(self, mark_id: str) -> None:
        mark = next((m for m in self.marks if m.id == mark_id), None)
        if mark is not None:
            self.clicked = f"{mark.id}, page {mark.page}: {mark.note}"

    def jump(self, mark_id: str) -> None:
        mark = next((m for m in self.marks if m.id == mark_id), None)
        if mark is not None and mark.rects:
            pdf_goto("pdf-marks", mark.page, mark.rects[0])

    def find_next(self) -> None:
        text = self.query.value.strip()
        if text:
            pdf_find("pdf-find", text)
        else:
            toast("Type a word to find")
