"""Whiteboard export: PNG and PDF through Qt, the public wiring, and the rule for local pictures from the page."""

import os
import struct
import sys

import pytest

import ardor
from ardor import App, Shape, State, Whiteboard
from ardor.components.whiteboard.raster import shapes_to_pdf, shapes_to_png
from ardor.showcase import registry
from ardor.testing import Tester

from .wire import wire

PNG = "data:image/png;base64,iVBORw0KGgo="
BOX = (Shape("a", "rect", 0, 0, 100, 50, text="Hi"),)  # with the 16 padding: 132 x 82
NAMES = (
    "shapes_to_svg",
    "export_png",
    "shapes_to_png",
    "shapes_to_pdf",
    "shapes_to_canvas",
    "canvas_to_shapes",
    "canvas_losses",
)


def size_of(png: bytes) -> tuple[int, int]:
    return struct.unpack(">II", png[16:24])  # width and height in the IHDR chunk


def test_export_functions_are_public_and_shown_on_the_whiteboard_page():
    for name in NAMES:
        assert name in ardor.__all__
        assert registry.COVERED[name] == "Whiteboard"


@pytest.mark.parametrize("export", [shapes_to_png, shapes_to_pdf])
def test_png_and_pdf_raise_a_clear_error_without_qt(monkeypatch, export):
    monkeypatch.setitem(sys.modules, "qtpy", None)  # makes `import qtpy` fail
    with pytest.raises(RuntimeError, match="needs Qt"):
        export(BOX)


def test_png_rejects_a_scale_outside_the_limits():
    with pytest.raises(ValueError, match="scale"):
        shapes_to_png(BOX, scale=0)


# the tests below draw with Qt: no window, but `pytest -m native` only
@pytest.fixture(scope="module")
def qt_app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    gui = pytest.importorskip("qtpy.QtGui", exc_type=ImportError)
    pytest.importorskip("qtpy.QtSvg", exc_type=ImportError)
    return gui.QGuiApplication.instance() or gui.QGuiApplication([])


@pytest.mark.native
@pytest.mark.parametrize(("scale", "expected"), [(1, (132, 82)), (2, (264, 164))])
def test_png_has_the_signature_and_the_size_of_the_board(qt_app, scale, expected):
    png = shapes_to_png(BOX, scale=scale)
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    assert size_of(png) == expected


@pytest.mark.native
def test_png_draws_the_theme_background_and_the_shapes(qt_app):
    from qtpy.QtGui import QImage

    for theme, back in (("light", 0xFFFFFFFF), ("dark", 0xFF0A0A0A)):
        image = QImage.fromData(shapes_to_png(BOX, scale=1, theme=theme))
        assert image.pixel(1, 1) == back
        assert image.pixel(66, 41) != back or image.pixel(16, 41) != back  # the border of the box is drawn


@pytest.mark.native
def test_png_and_pdf_skip_remote_images_and_keep_data_images(qt_app):
    remote = Shape("r", "image", 0, 0, 60, 60, src="https://example.com/a.png")
    local = Shape("l", "image", 0, 0, 60, 60, src=PNG)
    assert size_of(shapes_to_png([remote], scale=1)) == (32, 32)  # nothing left to draw: only the padding
    assert size_of(shapes_to_png([local], scale=1)) == (92, 92)
    assert shapes_to_pdf([remote]).startswith(b"%PDF")


@pytest.mark.native
def test_pdf_starts_with_the_pdf_header(qt_app):
    pdf = shapes_to_pdf(BOX, theme="dark")
    assert pdf.startswith(b"%PDF")
    assert b"%%EOF" in pdf[-32:]


@pytest.mark.native
def test_png_and_pdf_of_an_empty_board_are_valid(qt_app):
    assert shapes_to_png([]).startswith(b"\x89PNG")
    assert shapes_to_pdf([]).startswith(b"%PDF")


# ---------------------------------------------------------------- local pictures from the page
HELD = "file:///home/me/held.png"
PICTURE = {"id": "i", "type": "image", "x": 0, "y": 0, "w": 50, "h": 50}


class Board(State):
    shapes: tuple[Shape, ...] = (Shape("i", "image", 0, 0, 50, 50, src=HELD),)
    mine: tuple[Shape, ...] = (Shape("i", "image", 0, 0, 50, 50, src="pictures/mine.png"),)
    got: tuple[Shape, ...] = ()

    def draw(self, shapes: tuple[Shape, ...]) -> None:
        self.got = shapes


def view(s: Board):
    yield Whiteboard(Board.shapes, key="bound")
    yield Whiteboard(s.mine, on_change=Board.draw, key="manual")


def make() -> Tester:
    return Tester(App(Board(), view))


@pytest.mark.parametrize("src", [HELD, PNG, "https://example.com/a.png"])
def test_page_may_keep_the_local_picture_the_app_put_there_and_bring_remote_ones(src):
    t = make()
    t.send("bound", "change", wire([{**PICTURE, "src": src}]))
    assert t.state.shapes[0].src == src
    t.close()


@pytest.mark.parametrize("src", ["file:///etc/passwd", "/etc/passwd", "other.png", "C:\\secret.png"])
def test_page_cannot_name_a_new_local_file(src):
    t = make()
    t.send("bound", "change", wire([{**PICTURE, "src": src}]))  # refused: the error is logged, the state stays
    assert t.state.shapes[0].src == HELD
    t.close()


def test_the_rule_also_holds_with_an_on_change_handler():
    t = make()
    t.send("manual", "change", wire([{**PICTURE, "src": "pictures/mine.png"}]))
    assert t.state.got[0].src == "pictures/mine.png"
    t.send("manual", "change", wire([{**PICTURE, "src": HELD}]))  # held by the other board, not by this one
    assert t.state.got[0].src == "pictures/mine.png"
    t.close()


def test_the_app_can_still_write_local_pictures_in_python():
    node = Whiteboard((Shape("p", "image", src="file:///tmp/a.png"),))
    assert node.props["shapes"][0]["src"] == "file:///tmp/a.png"


def test_svg_export_keeps_svg_data_images():
    svg = ardor.shapes_to_svg([Shape("i", "image", 0, 0, 40, 40, src="data:image/svg+xml;base64,PHN2Zz48L3N2Zz4=")])
    assert svg.count("<image") == 1
