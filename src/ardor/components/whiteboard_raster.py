"""PNG and PDF export of `Whiteboard` shapes: `shapes_to_svg` drawn by Qt's SVG renderer, or by the page.

`shapes_to_png` and `shapes_to_pdf` need Qt and a running Qt application, which is native mode on Linux
(`ardor[qt]`). Anywhere else (web mode, Windows or macOS without Qt) they raise `RuntimeError`. `export_png` is the
effect that works in every mode: the page draws the same SVG on a canvas. Remote (http/https) images are never
fetched: they are left out of the PNG and the PDF.
"""

from __future__ import annotations

import base64
import re
import struct
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from ..effects import _sink, save_file, toast
from ..tree import Callback
from .whiteboard_svg import field, shapes_to_svg

DATA_IMAGE = re.compile(r"^data:image/", re.I)
PDF_DPI = 72  # one unit of the board is one point on the page
MAX_SCALE = 8  # pixels per board unit
MAX_PNG = 32_000_000  # bytes of the PNG the page sends back (native mode: its bridge has no request limit)
MAX_SIDE = 16_384  # pixels of one side of that PNG; the page never draws more
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PNG_HEADER = 33  # signature, IHDR chunk header and its 13 bytes of data
PNG_NAME = re.compile(r"\w[\w .()-]{0,98}\.png", re.IGNORECASE)  # a plain file name: no folder, no dot-dot


def _qt() -> Any:
    """The Qt modules the export needs, or `RuntimeError` when Qt or its application is not there."""
    try:
        from qtpy import QtCore, QtGui, QtSvg
    except ImportError as exc:
        raise RuntimeError("PNG and PDF export needs Qt (native mode, `ardor[qt]`); use shapes_to_svg here") from exc
    if QtGui.QGuiApplication.instance() is None:
        raise RuntimeError("PNG and PDF export needs a running Qt application (native mode); use shapes_to_svg here")
    return QtCore, QtGui, QtSvg


def _local(shapes: Iterable[Any]) -> list[Any]:
    """The shapes without the images that would have to be fetched."""
    return [s for s in shapes if s.type != "image" or DATA_IMAGE.match(field(s, "src"))]


def _renderer(shapes: Iterable[Any], theme: str, qt: Any) -> tuple[Any, float, float]:
    svg = shapes_to_svg(_local(shapes), theme=theme)
    renderer = qt[2].QSvgRenderer(qt[0].QByteArray(svg.encode()))
    size = renderer.defaultSize()
    return renderer, size.width(), size.height()


def shapes_to_png(shapes: Iterable[Any], *, scale: float = 2, theme: str = "light") -> bytes:
    """The board as PNG bytes, `scale` pixels per board unit. Raises `RuntimeError` without Qt (see the module)."""
    if not 0 < scale <= 8:
        raise ValueError("scale must be above 0 and at most 8")
    qt = _qt()
    renderer, w, h = _renderer(shapes, theme, qt)
    image = qt[1].QImage(max(1, round(w * scale)), max(1, round(h * scale)), qt[1].QImage.Format.Format_ARGB32)
    image.fill(qt[1].QColor("white"))
    painter = qt[1].QPainter(image)
    painter.setRenderHint(qt[1].QPainter.RenderHint.Antialiasing)
    renderer.render(painter)
    painter.end()
    data, buffer = qt[0].QByteArray(), None
    buffer = qt[0].QBuffer(data)
    buffer.open(qt[0].QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    buffer.close()
    return bytes(data)


def shapes_to_pdf(shapes: Iterable[Any], *, theme: str = "light") -> bytes:
    """The board as a one page vector PDF, one point per board unit. Raises `RuntimeError` without Qt."""
    qt = _qt()
    renderer, w, h = _renderer(shapes, theme, qt)
    data = qt[0].QByteArray()
    buffer = qt[0].QBuffer(data)
    buffer.open(qt[0].QIODevice.OpenModeFlag.WriteOnly)
    pdf = qt[1].QPdfWriter(buffer)
    pdf.setResolution(PDF_DPI)
    pdf.setPageSize(qt[1].QPageSize(qt[0].QSizeF(w, h), qt[1].QPageSize.Unit.Point))
    pdf.setPageMargins(qt[0].QMarginsF(0, 0, 0, 0))
    painter = qt[1].QPainter(pdf)
    renderer.render(painter)
    painter.end()
    buffer.close()
    return bytes(data)


def _page_png(data: Any) -> bytes:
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


def _write(path: str, png: bytes) -> None:
    try:
        Path(path).write_bytes(png)
    except OSError as exc:
        toast(f"Could not save the PNG: {exc}", tone="destructive")
    else:
        toast(f"Saved {path}", tone="success")


def _ask_where(name: str) -> Any:
    """The handler of the PNG that came back: asks where to save it, and writes it there."""

    def ask(state: Any, png: bytes) -> None:
        save_file(lambda _state, path: _write(path, png), name=name, types=("PNG (*.png)",))

    return ask


def export_png(shapes: Iterable[Any], *, name: str = "board.png", scale: float = 2, theme: str = "light") -> None:
    """Saves the board as a PNG, in any mode: the page draws `shapes_to_svg` on a canvas (no Qt needed). Native mode
    asks where to save it; `--web` downloads `name` in the browser. `scale` is pixels per board unit (a very large
    board is drawn smaller). Call it from a handler. Remote images are left out, as in `shapes_to_png`."""
    if isinstance(scale, bool) or not isinstance(scale, (int, float)) or not 0 < scale <= MAX_SCALE:
        raise ValueError(f"scale must be above 0 and at most {MAX_SCALE}")
    if not isinstance(name, str) or not PNG_NAME.fullmatch(name):
        raise ValueError(f"name must be a plain file name ending in .png, got {name!r:.40}")
    job = {"svg": shapes_to_svg(_local(shapes), theme=theme), "scale": scale, "name": name}

    def send(session: Any) -> None:
        answer = Callback(_ask_where(name), clean=_page_png) if session.screen.transport.native else None
        session.run_in_page("png", job, answer)

    _sink("export_png").actions.append(send)
