"""The Image page."""

from __future__ import annotations

from ardor import Column, Image, Row, Text

from ...components import demo, page
from ...data.media import PHOTO, PHOTO_GREEN, PHOTO_WARM
from ...registry import docs


def image_basic():
    yield Image(PHOTO, alt="Mountains at dusk", width=96, height=48)


def image_fit():
    with Row(gap=3, align="start"):
        for fit in ("cover", "contain", "fill"):
            with Column(gap=1, align="center"):
                yield Image(
                    PHOTO_WARM,
                    alt=f"Dune, fit {fit}",
                    fit=fit,
                    width=36,
                    height=36,
                    css={"border": "1px solid var(--border)"},
                )
                yield Text(fit, mono=True, size="xs", muted=True)


def image_rounded():
    with Row(gap=3):
        yield Image(PHOTO_GREEN, alt="Green valley", width=28, height=28, css={"border-radius": "9999px"})
        yield Image(PHOTO, alt="Mountains", width=44, height=28, css={"border-radius": "0.75rem"})


@docs("content", "Image")
def image_page(s):
    yield page(
        "Image",
        "A local, remote or `data:` image, with `alt` for screen readers and `fit` for the crop.",
        demo(image_basic, "Default", "Give `width` and `height`; without them the image takes its source size."),
        demo(
            image_fit,
            "Fit",
            "`fit` is `object-fit`: `cover` crops, `contain` shows it whole, `fill` stretches.",
            width=30,
        ),
        demo(image_rounded, "Corners", 'Round them with `css={"border-radius": ...}`.'),
        props={
            "src": "Path, URL or `data:`.",
            "trusted": "True: accepts `src` on localhost or an internal network (your own address, not external data).",
            "alt": "Alternative text, read by screen readers.",
            "fit": "`cover`, `contain`, `fill`, `none` or `scale-down`.",
        },
    )
