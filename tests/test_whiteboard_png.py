"""Whiteboard: `export_png`, the PNG drawn by the page. Python builds the SVG, checks what comes back and saves it."""

import base64
import struct
import time
import zlib
from pathlib import Path

import pytest

from ardor import App, Shape, State, Whiteboard, export_png
from ardor.components.svg_export import MAX_PNG, MAX_SIDE, PNG_SIGNATURE
from ardor.components.svg_export import page_png as _page_png
from ardor.testing import Tester

SHAPES = (
    Shape("a", "rect", 0, 0, 100, 50, text="Hi"),
    Shape("far", "image", 0, 0, 40, 40, src="https://example.com/a.png"),
    Shape("near", "image", 50, 0, 40, 40, src="data:image/png;base64,iVBORw0KGgo="),
)


def png(width: int = 3, height: int = 2) -> bytes:
    """A real PNG: white pixels, so the checks have something to decode."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    rows = b"".join(b"\x00" + b"\xff" * 3 * width for _ in range(height))
    return PNG_SIGNATURE + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


ARGS: dict = {}  # what the test passes to `export_png`


class Board(State):
    def save(self) -> None:
        export_png(SHAPES, **ARGS)


def view(s: Board):
    yield Whiteboard(SHAPES, key="wb")


def make(**args) -> Tester:
    ARGS.clear()
    ARGS.update(args)
    return Tester(App(Board(), view))


def job(t: Tester) -> dict:
    return next(p[1] for p in reversed(t.patches) if p[0] == "png")


def saved(t: Tester, path: Path) -> None:
    """Waits for the save: the dialog answer reaches the queue after the Tester thinks it is idle."""
    deadline = time.monotonic() + 3
    while not (path.exists() and path.stat().st_size) and time.monotonic() < deadline:
        time.sleep(0.01)
    t.settle()


def run(t: Tester) -> None:
    t.session.apply_handler(Board.save)
    t.settle()


def test_native_job_carries_the_svg_and_an_id_python_made():
    t = make(name="mine.png", scale=3, theme="dark")
    run(t)
    asked = job(t)
    assert asked["id"].startswith("png-")
    assert (asked["name"], asked["scale"]) == ("mine.png", 3)
    assert asked["svg"].startswith("<svg")
    assert "#0a0a0a" in asked["svg"]  # the dark background
    assert "example.com" not in asked["svg"]  # a remote image would taint the canvas
    assert asked["svg"].count("<image") == 1  # the data URL is drawn


def test_the_answer_asks_where_to_save_and_writes_the_png(tmp_path: Path):
    t = make()
    run(t)
    target = tmp_path / "board.png"
    t.transport.file_answers.append(str(target))
    t.session.event(job(t)["id"], "done", b64(png()))
    saved(t, target)
    assert target.read_bytes() == png()
    assert t.toasts == [f"Saved {target}"]


def test_the_job_answers_once_and_only_by_its_id(tmp_path: Path):
    t = make()
    run(t)
    ident = job(t)["id"]
    target = tmp_path / "a.png"
    t.session.event("png-999", "done", b64(png()))  # an id Python never made
    t.session.event(ident, "other", b64(png()))  # not the answer
    t.settle()
    assert not t.transport.file_answers
    assert not t.toasts
    t.transport.file_answers.append(str(target))
    t.session.event(ident, "done", b64(png()))
    saved(t, target)
    assert target.exists()
    t.transport.file_answers.append(str(tmp_path / "b.png"))
    t.session.event(ident, "done", b64(png()))  # answered already
    t.settle()
    assert not (tmp_path / "b.png").exists()


@pytest.mark.parametrize(
    "bad",
    [
        None,
        5,
        b"bytes",
        "not base64!",
        b64(b"GIF89a" + b"\x00" * 40),  # not a PNG
        b64(PNG_SIGNATURE + b"\x00" * 8),  # too short
        b64(png(MAX_SIDE + 1, 1)),
        b64(png(1, MAX_SIDE + 1)),
        b64(png(0, 1)),
        "A" * (MAX_PNG * 4 // 3 + 8),  # over the total size
    ],
)
def test_what_the_page_sends_is_checked(bad, tmp_path: Path):
    with pytest.raises(ValueError, match=r"PNG|base64"):
        _page_png(bad)
    t = make()
    run(t)
    t.transport.file_answers.append(str(tmp_path / "x.png"))
    t.session.event(job(t)["id"], "done", bad)
    t.settle()
    assert not (tmp_path / "x.png").exists()


def test_the_limits_are_inclusive():
    assert _page_png(b64(png(MAX_SIDE, 1)))[:8] == PNG_SIGNATURE


def test_in_the_browser_the_page_downloads_and_python_hears_nothing():
    t = make()
    t.transport.native = False  # a web transport: no save dialog, so no answer to wait for
    run(t)
    assert "id" not in job(t)
    assert not [k for k in t.session.screen.handlers if isinstance(k, str)]


@pytest.mark.parametrize("args", [{"scale": 0}, {"scale": 9}, {"scale": True}, {"scale": "2"}])
def test_scale_is_checked(args):
    with pytest.raises(ValueError, match="scale"):
        export_png(SHAPES, **args)


@pytest.mark.parametrize("name", ["", "a/b.png", "../x.png", "x.txt", ".png", "a\\b.png", "a" * 120 + ".png", 5])
def test_name_must_be_a_plain_png_file_name(name):
    with pytest.raises(ValueError, match="name"):
        export_png(SHAPES, name=name)


def test_theme_is_checked_and_it_needs_a_handler():
    with pytest.raises(ValueError, match="theme"):
        export_png(SHAPES, theme="neon")
    with pytest.raises(RuntimeError, match="handler"):
        export_png(SHAPES)
