"""Local media (audio, video, images) that a page may load: only files inside the folders in `App(media=[...])`.

`resolve` is the one check; the web server runs it again on every request, so a hand-made URL gets no further.
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path


class Url(str):
    """What `media_url()` returns. `Html` takes a `file:` `src` only from here, never from a plain string."""

    __slots__ = ()


def folders(items: Iterable[str | os.PathLike[str]]) -> tuple[Path, ...]:
    """The allowed folders, resolved. Each must exist."""
    items = tuple(items)
    out = tuple(Path(item).expanduser().resolve() for item in items)
    for item, folder in zip(items, out, strict=True):
        if not folder.is_dir():
            raise ValueError(f"App: media must be existing folders, got {os.fspath(item)!r}")
    return out


def resolve(path: str | os.PathLike[str], allowed: tuple[Path, ...]) -> Path:
    """The file's real path (symlinks and `..` resolved) when it is a file inside an allowed folder."""
    if not allowed:
        raise ValueError("media_url: the app allows no folders; pass App(media=[folder, ...])")
    file = Path(path).expanduser().resolve()
    if not any(file.is_relative_to(folder) for folder in allowed):
        raise ValueError(f"media_url: path must be inside App(media=...), got {os.fspath(path)!r}")
    if not file.is_file():
        raise ValueError(f"media_url: path must be a file, got {os.fspath(path)!r}")
    return file
