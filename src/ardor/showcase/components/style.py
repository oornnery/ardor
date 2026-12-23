"""Style constants shared by the pages: the reading width, the demo stage and bordered boxes."""

from __future__ import annotations

READING = {"max-width": "56rem", "width": "100%", "margin": "0 auto"}  # reading width of the page
ROOMY = "clamp(1rem, 4vw, 2rem)"  # padding that shrinks with the window
STAGE = {
    "min-height": "10rem",
    "border": "1px solid var(--border)",
    "border-radius": "var(--radius)",
    "background": "var(--background)",
}
PHONE = {
    "width": "24.375rem",
    "max-width": "100%",
    "height": "44rem",
    "border": "1px solid var(--border)",
    "border-radius": "1.75rem",
    "overflow": "hidden",
    "contain": "layout paint",  # what is fixed to the window stays inside the frame
}
BOX = {"border": "1px solid var(--border)", "border-radius": "0.5rem"}  # a bordered box for layout demos
FRAME = {**BOX, "overflow": "hidden"}  # the same box, clipping what overflows
SCREEN = {**FRAME, "contain": "layout paint"}  # a window drawn in the page: a Fab stays inside it
