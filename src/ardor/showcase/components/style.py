"""Style constants shared by the pages: the reading width, the demo stage and bordered boxes."""

from __future__ import annotations

READING = {"max-width": "56rem", "width": "100%", "margin": "0 auto"}  # reading width of the page
STAGE = {
    "min-height": "10rem",
    "border": "1px solid var(--border)",
    "border-radius": "var(--radius)",
    "background": "var(--background)",
}
BOX = {"border": "1px solid var(--border)", "border-radius": "0.5rem"}  # a bordered box for layout demos
FRAME = {**BOX, "overflow": "hidden"}  # the same box, clipping what overflows
