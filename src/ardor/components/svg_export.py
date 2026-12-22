"""Saving an SVG the app built as a PNG or an SVG file, in every mode: the page draws it on a canvas.

`export_svg` is the one effect behind `export_png` (Whiteboard) and `export_chart`. Native mode asks where to save
the file; `--web` downloads it in the browser. What the page sends back is checked here before it is written.
"""

from __future__ import annotations

import base64
import re
import struct
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal

from ..effects.effects import _sink, save_file, toast
from ..l10n import t
from ..tree import Callback

type ExportFormat = Literal["png", "svg"]

MAX_SCALE = 8  # pixels per drawing unit
MAX_PNG = 32_000_000  # bytes of the PNG the page sends back (native mode: its bridge has no request limit)
MAX_SIDE = 16_384  # pixels of one side of that PNG; the page never draws more
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PNG_HEADER = 33  # signature, IHDR chunk header and its 13 bytes of data
FILE_TYPES = {"png": "PNG (*.png)", "svg": "SVG (*.svg)"}


def check_export(name: Any, scale: Any, format: Any = "png") -> None:
    """Raises `ValueError` for a `format` that is not png or svg, a `scale` outside the limits, or a `name` that is
    not a plain file name (no folder, no dot-dot) ending in the format."""
    if format not in FILE_TYPES:
        raise ValueError(f"format must be 'png' or 'svg', got {format!r}")
    if isinstance(scale, bool) or not isinstance(scale, (int, float)) or not 0 < scale <= MAX_SCALE:
        raise ValueError(f"scale must be above 0 and at most {MAX_SCALE}")
    if not isinstance(name, str) or not re.fullmatch(rf"\w[\w .()-]{{0,98}}\.{format}", name, re.IGNORECASE):
        raise ValueError(f"name must be a plain file name ending in .{format}, got {name!r:.40}")


def page_png(data: Any) -> bytes:
    """The PNG the page sends back (base64 text): the signature, the header and the sizes are checked."""
    if not isinstance(data, str) or len(data) > MAX_PNG * 4 // 3 + 4:
        raise ValueError(f"the PNG must be base64 text of at most {MAX_PNG} bytes")
    try:
        png = base64.b64decode(data, validate=True)
    except ValueError:
        raise ValueError("the PNG is not valid base64") from None
    if len(png) < PNG_HEADER or not png.startswith(PNG_SIGNATURE) or png[12:16] != b"IHDR":
        raise ValueError("the page did not send a PNG")
    width, height = struct.unpack(">II", png[16:24])
    if not (0 < width <= MAX_SIDE and 0 < height <= MAX_SIDE):
        raise ValueError(f"the PNG sides must be 1 to {MAX_SIDE} pixels")
    return png


def _write(path: str, data: bytes, format: str) -> None:
    try:
        Path(path).write_bytes(data)
    except OSError as exc:
        toast(t("export.save_failed", format=format.upper(), error=exc), tone="destructive")
    else:
        toast(t("export.saved", path=path), tone="success")


def _saver(data: bytes, format: str) -> Callable[[Any, str], None]:
    return lambda _state, path: _write(path, data, format)


def _ask_where(name: str) -> Callable[[Any, bytes], None]:
    """The handler of the PNG that came back: asks where to save it, and writes it there."""

    def ask(state: Any, png: bytes) -> None:
        save_file(_saver(png, "png"), name=name, types=(FILE_TYPES["png"],))

    return ask


def export_svg(
    svg: str | Callable[[Any], str],
    *,
    name: str,
    scale: float,
    format: ExportFormat = "png",
    effect: str = "export_png",
) -> None:
    """Call it from a handler (`effect` names the caller in the error), after `check_export`. `svg` is the text, or
    a function of the session that makes it when the effect runs. The PNG is drawn by the page, then (native) saved
    through a dialog or (web) downloaded; an SVG needs no drawing, so native mode saves it itself."""

    def send(session: Any) -> None:
        svg_text = svg if isinstance(svg, str) else svg(session)
        job = {"svg": svg_text, "scale": scale, "name": name, "format": format}
        native = session.screen.transport.native
        if format == "svg" and native:
            options = {"save_filename": name, "file_types": (FILE_TYPES["svg"],)}
            session.file_dialog("save", _saver(svg_text.encode(), "svg"), options)
            return
        answer = Callback(_ask_where(name), clean=page_png) if native else None
        session.run_in_page("png", job, answer)

    _sink(effect).actions.append(send)
