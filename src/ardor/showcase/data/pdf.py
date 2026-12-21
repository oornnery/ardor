"""A small PDF made by hand: the sample document of the `PdfView` page and of its tests. No third-party file."""

from __future__ import annotations

from collections.abc import Sequence

PAGE_W, PAGE_H = 612, 792  # US Letter, in points
MARGIN = 72
FONT_SIZE = 14
LEADING = 22  # distance between two baselines
TITLE_SIZE = 24


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _page_stream(lines: Sequence[str]) -> bytes:
    """Text operators for one page: the first line is a title, the rest is body text. Latin-1 only."""
    ops = ["BT"]
    y = PAGE_H - MARGIN
    for i, line in enumerate(lines):
        size = TITLE_SIZE if i == 0 else FONT_SIZE
        ops.append(f"/F1 {size} Tf 1 0 0 1 {MARGIN} {y} Tm ({_escape(line)}) Tj")
        y -= LEADING + (TITLE_SIZE - FONT_SIZE if i == 0 else 0)
    ops.append("ET")
    return "\n".join(ops).encode("latin-1")


def make_pdf(pages: Sequence[Sequence[str]]) -> bytes:
    """A PDF with one page per item; each item is the lines of text of the page (Helvetica, not embedded)."""
    objects: list[bytes] = [b"<< /Type /Catalog /Pages 2 0 R >>", b""]
    kids: list[int] = []
    font = 3
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for lines in pages:
        stream = _page_stream(lines)
        page_id, content_id = len(objects) + 1, len(objects) + 2
        kids.append(page_id)
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_W} {PAGE_H}] /Contents {content_id} 0 R "
            f"/Resources << /Font << /F1 {font} 0 R >> >> >>".encode()
        )
        objects.append(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream))
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {len(kids)} >>".encode()
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    return bytes(out)


def sample_pages() -> list[list[str]]:
    """Three pages with known words, for the showcase and the tests."""
    return [
        ["Ardor sample document", "The quick brown fox jumps over the lazy dog.", "Second line of page one."],
        ["Second page", "Select a phrase here and add a highlight.", "Pdf text stays real text."],
        ["Third page", "Last words of the sample.", "Thank you for reading."],
    ]
