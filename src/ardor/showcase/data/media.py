"""Sample images for the demos: SVGs in `data:`, so the showcase needs neither network nor files."""

from __future__ import annotations

import atexit
import shutil
import tempfile
from functools import cache
from pathlib import Path
from urllib.parse import quote, unquote

from .pdf import make_pdf, sample_pages


def landscape(sky: str, hill: str) -> str:
    """A simple landscape (sky, sun and two hills) as a `data:` URI, in the two given colors."""
    svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' width='640' height='360' viewBox='0 0 640 360'>"
        f"<rect width='640' height='360' fill='{sky}'/><circle cx='480' cy='110' r='44' fill='#fde68a'/>"
        f"<path d='M0 300 L170 150 L320 290 L440 200 L640 320 L640 360 L0 360Z' fill='{hill}' opacity='.75'/>"
        f"<path d='M0 330 L200 240 L400 320 L640 250 L640 360 L0 360Z' fill='{hill}'/></svg>"
    )
    return f"data:image/svg+xml,{quote(svg)}"


PHOTO = landscape("#bfdbfe", "#334155")
PHOTO_WARM = landscape("#fed7aa", "#7c2d12")
PHOTO_GREEN = landscape("#bbf7d0", "#14532d")


def portrait(bg: str) -> str:
    """A generic bust (head and shoulders) on `bg`, for the demo avatars."""
    svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' width='96' height='96'>"
        f"<rect width='96' height='96' fill='{bg}'/><circle cx='48' cy='38' r='17' fill='#fff' opacity='.9'/>"
        "<rect x='20' y='60' width='56' height='40' rx='24' fill='#fff' opacity='.9'/></svg>"
    )
    return f"data:image/svg+xml,{quote(svg)}"


AVATAR = portrait("#94a3b8")
AVATAR_WARM = portrait("#fb923c")
AVATAR_GREEN = portrait("#4ade80")


@cache
def sample_folder() -> Path:
    """A temporary folder with `photo.svg` and `sample.pdf`: the folder `App(media=[...])` allows, for the demos."""
    folder = Path(tempfile.mkdtemp(prefix="ardor-showcase-"))
    atexit.register(shutil.rmtree, folder, ignore_errors=True)
    svg = unquote(PHOTO.removeprefix("data:image/svg+xml,"))
    (folder / "photo.svg").write_text(svg, encoding="utf-8")
    (folder / "sample.pdf").write_bytes(make_pdf(sample_pages()))
    return folder
