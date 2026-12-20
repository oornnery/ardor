"""The Carousel page."""

from __future__ import annotations

from ardor import Card, Carousel, Image, Text

from ...components import demo, page
from ...data.media import PHOTO, PHOTO_GREEN, PHOTO_WARM
from ...registry import docs
from .state import LayoutState


def carousel_basic(s):
    with Carousel(index=LayoutState.slide, label="Destinations", width=96):
        yield Card(Image(PHOTO, alt="Ridge", height=40), title="Ridge", description="Trails and cold air.")
        yield Card(Image(PHOTO_WARM, alt="Desert", height=40), title="Desert", description="Dunes at sunset.")
        yield Card(
            Image(PHOTO_GREEN, alt="Valley", height=40), title="Valley", description="Fields as far as the eye can see."
        )
    yield Text(f"Slide {s.layout.slide + 1} of 3", muted=True, size="sm")


def carousel_loop(s):
    with Carousel(index=LayoutState.slide_loop, loop=True, label="Testimonials", width=96):
        yield Card(
            Text("“Installed in ten minutes and we already use it every day.”", muted=True), title="Mary, design"
        )
        yield Card(
            Text("“I swapped Electron for this and the window opens instantly.”", muted=True), title="Paul, backend"
        )
        yield Card(Text("“The screens match shadcn, only in Python.”", muted=True), title="Julia, product")


def carousel_auto(s):
    with Carousel(index=LayoutState.slide_auto, loop=True, autoplay=4, label="Highlights", width=96):
        yield Card(
            Text("Pauses on hover or focus, and does not run with reduced motion.", muted=True), title="Automatic"
        )
        yield Card(Text("Drag with the mouse or a finger to change slides.", muted=True), title="Drag")
        yield Card(Text("The dots below also jump straight to the slide.", muted=True), title="Dots")


@docs("layout", "Carousel")
def carousel_page(s):
    yield page(
        "Carousel",
        "One slide at a time, with round buttons and the keyboard arrows.",
        demo(carousel_basic, "Default", "`index` binds to the current slide in the state."),
        demo(carousel_loop, "Looping", "With `loop=True` the last slide goes back to the first."),
        demo(carousel_auto, "Automatic", "`autoplay=4` switches every 4 seconds; drag or use the dots."),
        props={
            "autoplay": "Seconds between switches. Pauses on hover, on focus and with reduced motion.",
            "indicators": "Clickable dots below the carousel (default `True`).",
            "index": "The current slide (0 is the first). Accepts a state field.",
            "loop": "Goes back to the start after the last slide.",
            "on_change": "Handler that receives the index; replaces the automatic write.",
            "label": "Name of the carousel for screen readers.",
        },
    )
