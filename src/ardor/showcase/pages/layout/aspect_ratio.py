"""The AspectRatio page."""

from __future__ import annotations

from ardor import AspectRatio, Center, Icon, Image, Row, Text

from ...components import demo, page
from ...data.media import PHOTO, PHOTO_GREEN, PHOTO_WARM
from ...registry import docs


def aspect_video():
    with AspectRatio(ratio=16 / 9, width=96):
        yield Image(PHOTO, alt="Mountains at dusk")


def aspect_ratios():
    with Row(gap=3, align="start"):
        with AspectRatio(ratio=1, width=36):
            yield Image(PHOTO_WARM, alt="Dune at sunset")
        with AspectRatio(ratio=4 / 3, width=48):
            yield Image(PHOTO_GREEN, alt="Green hills")


def aspect_content():
    with AspectRatio(ratio=21 / 9, width=96):
        yield Center(Icon("video", size=28), Text("Video coming soon", muted=True, size="sm"), gap=3)


@docs("layout", "AspectRatio")
def aspect_ratio_page(s):
    yield page(
        "AspectRatio",
        "A box that keeps its proportion while the width changes: images, videos and thumbnails.",
        demo(aspect_video, "16 by 9", "The default. The height comes from the width."),
        demo(aspect_ratios, "Other ratios", "`ratio=1` is square; `4 / 3` is that of a photo."),
        demo(aspect_content, "With content", "Works for any child, not just images."),
        props={"ratio": "Width divided by height (default `16 / 9`)."},
    )
