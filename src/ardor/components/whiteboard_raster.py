"""PNG and PDF export of `Whiteboard` shapes: `shapes_to_svg` drawn by Qt's SVG renderer, or by the page.

`shapes_to_png` and `shapes_to_pdf` need Qt and a running Qt application, which is native mode on Linux
(`ardor[qt]`). Anywhere else (web mode, Windows or macOS without Qt) they raise `RuntimeError`. `export_png` is the
effect that works in every mode: the page draws the same SVG on a canvas. Remote (http/https) images are never
fetched: they are left out of the PNG and the PDF.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

from .svg_export import MAX_SCALE, check_export, export_svg
from .whiteboard_svg import field, shapes_to_svg

DATA_IMAGE = re.compile(r"^data:image/", re.I)
PDF_DPI = 72  # one unit of the board is one point on the page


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
    if not 0 < scale <= MAX_SCALE:
        raise ValueError(f"scale must be above 0 and at most {MAX_SCALE}")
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


def export_png(shapes: Iterable[Any], *, name: str = "board.png", scale: float = 2, theme: str = "light") -> None:
    """Saves the board as a PNG, in any mode: the page draws `shapes_to_svg` on a canvas (no Qt needed). Native mode
    asks where to save it; `--web` downloads `name` in the browser. `scale` is pixels per board unit (a very large
    board is drawn smaller). Call it from a handler. Remote images are left out, as in `shapes_to_png`."""
    check_export(name, scale)
    export_svg(shapes_to_svg(_local(shapes), theme=theme), name=name, scale=scale)
