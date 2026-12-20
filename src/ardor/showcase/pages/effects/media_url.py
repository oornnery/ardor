"""The media_url page."""

from __future__ import annotations

from ardor import Image, media_url

from ...components import demo, page
from ...data.media import sample_folder
from ...registry import docs


def media_basic(s):
    yield Image(media_url(sample_folder() / "photo.svg"), alt="A landscape", width=48, height=24)


@docs("effects", "media_url")
def media_url_page(s):
    yield page(
        "media_url",
        "The URL that lets a page show or play a local file (`Image`, `<audio>`, `<video>`). Only files inside the "
        "folders of `App(media=[...])` work; any other path raises `ValueError`.",
        demo(
            media_basic,
            "Image from a folder",
            "The file comes from a folder the showcase allows with `App(media=[folder])`.",
        ),
        props={
            "path": "A file inside a folder of `App(media=...)`. Symlinks and `..` are resolved first; a path "
            "outside, a folder or a missing file raises `ValueError`.",
        },
    )
