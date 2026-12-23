"""PdfView: props, events and effects are validated, effects send to the page without a tree diff, pdf.js is served."""

import hashlib
import http.client
import re
import threading
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest

from ardor import App, PdfHighlight, PdfSelection, PdfView, State, pdf_find, pdf_goto, vendor
from ardor.components.pdf_view import COLORS, HIGHLIGHTS_MAX, ID_MAX, PAGES_MAX, RECTS_MAX, SELECTED_MAX
from ardor.showcase.data.pdf import make_pdf, sample_pages
from ardor.testing import Tester
from ardor.transport.web import WebTransport

RECT = (10.0, 20.0, 30.0, 5.0)


class Reader(State):
    page: int = 1
    zoom: str | float = "width"
    picked: PdfSelection | None = None
    clicked: str = ""

    def moved(self, n: int) -> None:
        self.page = n

    def zoomed(self, zoom: str | float) -> None:
        self.zoom = zoom

    def select(self, selection: PdfSelection) -> None:
        self.picked = selection

    def hit(self, mark_id: str) -> None:
        self.clicked = mark_id

    def goto(self) -> None:
        pdf_goto("doc", 3, RECT)

    def find(self) -> None:
        pdf_find("doc", "fox")


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    (tmp_path / "a.pdf").write_bytes(make_pdf(sample_pages()))
    return tmp_path


def make(folder: Path, **kwargs: Any) -> Tester:
    def view(s: Reader):
        yield PdfView(folder / "a.pdf", key="doc", **kwargs)

    return Tester(App(Reader(), view, media=[folder]))


def sends(t: Tester) -> list[Any]:
    return [p for p in t.patches if p[0] == "send"]


def run(t: Tester, fn, *args) -> None:
    t.session.submit(t.session.apply_handler, fn, *args).result()
    t.settle()


# ---------------------------------------------------------------- the sample PDF


def test_the_made_pdf_is_a_pdf_with_the_pages_asked_for():
    data = make_pdf(sample_pages())
    assert data.startswith(b"%PDF-1.4")
    assert data.rstrip().endswith(b"%%EOF")
    assert b"/Count 3" in data
    assert b"(The quick brown fox jumps over the lazy dog.) Tj" in data


# ---------------------------------------------------------------- PdfSelection and PdfHighlight


def test_a_selection_keeps_its_page_text_and_rects_as_floats():
    sel = PdfSelection(2, "hello", [(1, 2, 3, 4)])
    assert sel.rects == ((1.0, 2.0, 3.0, 4.0),)
    assert PdfSelection(1, "").rects == ()


@pytest.mark.parametrize(
    "bad",
    [
        {"page": 0, "text": "x"},
        {"page": PAGES_MAX + 1, "text": "x"},
        {"page": True, "text": "x"},
        {"page": 1.5, "text": "x"},
        {"page": 1, "text": 5},
        {"page": 1, "text": "x" * (SELECTED_MAX + 1)},
        {"page": 1, "text": "x", "rects": "abc"},
        {"page": 1, "text": "x", "rects": [(0, 0, 1)]},
        {"page": 1, "text": "x", "rects": [(0, 0, -1, 1)]},
        {"page": 1, "text": "x", "rects": [(0, 0, float("nan"), 1)]},
        {"page": 1, "text": "x", "rects": [(0, 0, float("inf"), 1)]},
        {"page": 1, "text": "x", "rects": [(0, 0, "1", 1)]},
        {"page": 1, "text": "x", "rects": [(True, 0, 1, 1)]},
        {"page": 1, "text": "x", "rects": [RECT] * (RECTS_MAX + 1)},
    ],
)
def test_a_bad_selection_is_refused(bad):
    with pytest.raises(ValueError, match="PdfSelection"):
        PdfSelection(**bad)


def test_a_highlight_goes_to_the_page_as_plain_data():
    mark = PdfHighlight("a", 2, [RECT], color="green", note="why")
    view = PdfView("http://example.com/a.pdf", highlights=[mark])
    assert view.props["highlights"] == [{"id": "a", "page": 2, "rects": (RECT,), "color": "green", "note": "why"}]
    assert "highlights" not in PdfView("http://example.com/a.pdf").props


@pytest.mark.parametrize("color", [*COLORS, "#aabbcc", "#AABBCC"])
def test_the_theme_tones_and_hex_colors_are_accepted(color):
    assert PdfHighlight("a", 1, (RECT,), color=color).color == color


@pytest.mark.parametrize(
    "bad",
    [
        {"id": ""},
        {"id": "x" * (ID_MAX + 1)},
        {"id": 5},
        {"page": 0},
        {"color": "pink"},
        {"color": "#abc"},
        {"color": "red; background: url(x)"},
        {"color": "#12345g"},
        {"note": "x" * 600},
        {"note": 5},
        {"rects": [(0, 0, -1, 0)]},
    ],
)
def test_a_bad_highlight_is_refused(bad):
    args: dict[str, Any] = {"id": "a", "page": 1, "rects": (RECT,)} | bad
    with pytest.raises(ValueError, match="PdfHighlight"):
        PdfHighlight(**args)


def test_highlights_must_be_a_list_of_highlights_and_the_first_ones_are_kept():
    for bad in ("oops", [1], [{"id": "a"}]):
        wrong: Any = bad
        with pytest.raises(ValueError, match="highlights"):
            PdfView("http://example.com/a.pdf", highlights=wrong)
    many = [PdfHighlight(str(i), 1, (RECT,)) for i in range(HIGHLIGHTS_MAX + 10)]
    assert len(PdfView("http://example.com/a.pdf", highlights=many).props["highlights"]) == HIGHLIGHTS_MAX


# ---------------------------------------------------------------- props and src


def test_props_reach_the_page_with_their_defaults():
    props = PdfView("http://example.com/a.pdf", key="k").props
    assert {k: v for k, v in props.items() if k != "icons"} == {
        "src": "http://example.com/a.pdf",
        "page": 1,
        "zoom": "width",
        "toolbar": True,
        "label": "PDF document",
    }
    assert {"prev", "next", "out", "in", "width", "fit", "error"} <= set(props["icons"])


@pytest.mark.parametrize(
    "kwargs",
    [
        {"page": 0},
        {"page": True},
        {"page": "2"},
        {"zoom": 0.1},
        {"zoom": 6},
        {"zoom": "fit"},
        {"zoom": True},
        {"height": "tall"},
        {"key": ""},
        {"key": True},
    ],
)
def test_bad_props_are_refused(kwargs):
    with pytest.raises(ValueError, match=r"PdfView|zoom|page"):
        PdfView("http://example.com/a.pdf", **kwargs)


@pytest.mark.parametrize("zoom", ["width", "page", 0.25, 1, 5, 2.5])
def test_zoom_takes_a_mode_or_a_number_in_range(zoom):
    assert PdfView("http://example.com/a.pdf", zoom=zoom).props["zoom"] == zoom


@pytest.mark.parametrize(
    "src",
    [
        "javascript:alert(1)",
        "data:application/pdf;base64,AAAA",
        "ftp://example.com/a.pdf",
        "//example.com/a.pdf",
        "http://localhost/a.pdf",
        "http://127.0.0.1:8000/a.pdf",
        "http://192.168.1.5/a.pdf",
        "http://[::1]/a.pdf",
        "",
        "  ",
        "x" * 3000,
        5,
        None,
    ],
)
def test_a_bad_or_internal_address_is_refused(src):
    with pytest.raises(ValueError, match="PdfView"):
        PdfView(src)


def test_an_internal_address_is_taken_when_it_is_trusted():
    assert PdfView("http://intranet.localhost/a.pdf", trusted=True).props["src"] == "http://intranet.localhost/a.pdf"


def test_a_local_file_inside_the_media_folders_gets_a_media_url(folder):
    for src in (folder / "a.pdf", str(folder / "a.pdf"), (folder / "a.pdf").as_uri()):
        t = make(folder)
        t.close()
        t = Tester(App(Reader(), lambda s, src=src: [PdfView(src, key="doc")], media=[folder]))
        assert t.find("doc").props["src"] == (folder / "a.pdf").as_uri()  # the fake transport serves file URLs
        t.close()


def test_a_local_file_outside_the_media_folders_is_refused(folder, tmp_path_factory, caplog):
    other = tmp_path_factory.mktemp("elsewhere")
    (other / "b.pdf").write_bytes(make_pdf([["x"]]))
    for path in (other / "b.pdf", folder / ".." / other.name / "b.pdf"):
        caplog.clear()
        t = Tester(App(Reader(), lambda s, path=path: [PdfView(path, key="doc")], media=[folder]))
        assert "must be inside App(media=" in caplog.text  # the view fails like any view error; no page is made
        with pytest.raises(LookupError):
            t.find("doc")  # the window shows the error instead
        t.close()


def test_a_file_that_is_missing_has_no_address_so_the_page_says_not_found(folder):
    t = Tester(App(Reader(), lambda s: [PdfView(folder / "gone.pdf", key="doc")], media=[folder]))
    assert "src" not in t.find("doc").props
    t.close()


# ---------------------------------------------------------------- events from the page


def test_page_and_zoom_come_as_numbers_and_modes(folder):
    t = make(folder, on_page=Reader.moved, on_zoom=Reader.zoomed)
    t.send("doc", "page", 4)
    assert t.state.page == 4
    t.send("doc", "zoom", 1.5)
    assert t.state.zoom == 1.5
    t.send("doc", "zoom", "page")
    assert t.state.zoom == "page"
    t.send("doc", "zoom", 9)  # the page rounds; a hair outside is clamped, not refused
    assert t.state.zoom == 5.0
    t.close()


@pytest.mark.parametrize(("name", "bad"), [("page", 0), ("page", "2"), ("page", True), ("zoom", "fit"), ("zoom", None)])
def test_a_bad_page_or_zoom_never_reaches_the_handler(folder, name, bad):
    t = make(folder, on_page=Reader.moved, on_zoom=Reader.zoomed)
    t.send("doc", name, bad)
    assert (t.state.page, t.state.zoom) == (1, "width")
    assert t.toasts
    t.close()


def test_a_selection_arrives_as_a_pdf_selection_with_its_text_capped(folder):
    t = make(folder, on_select=Reader.select)
    t.send("doc", "select", {"page": 2, "text": "word", "rects": [[1, 2, 3, 4]]})
    assert t.state.picked == PdfSelection(2, "word", ((1.0, 2.0, 3.0, 4.0),))
    t.send("doc", "select", {"page": 1, "text": "x" * (SELECTED_MAX + 50), "rects": []})
    assert t.state.picked is not None
    assert len(t.state.picked.text) == SELECTED_MAX
    t.close()


@pytest.mark.parametrize(
    "bad",
    [
        "x",
        {"page": 0, "text": "x"},
        {"page": 1, "text": 5},
        {"page": 1},
        {"page": 1, "text": "x", "rects": [[0, 0, -1, 1]]},
        {"page": 1, "text": "x", "rects": [[0, 0, 1]]},
    ],
)
def test_a_bad_selection_never_reaches_the_handler(folder, bad):
    t = make(folder, on_select=Reader.select)
    t.send("doc", "select", bad)
    assert t.state.picked is None
    assert t.toasts
    t.close()


def test_a_click_on_a_highlight_gives_its_id(folder):
    t = make(folder, on_highlight=Reader.hit, highlights=[PdfHighlight("mark", 1, (RECT,))])
    t.send("doc", "highlight", "mark")
    assert t.state.clicked == "mark"
    t.send("doc", "highlight", 5)
    assert t.state.clicked == "mark"
    assert t.toasts
    t.close()


def test_handlers_are_wired_only_when_given(folder):
    assert PdfView("http://example.com/a.pdf").events == {}
    t = make(folder, on_page=Reader.moved, on_select=Reader.select)
    assert set(t.find("doc").events) == {"page", "select"}
    t.close()


# ---------------------------------------------------------------- effects


def test_goto_and_find_are_patches_for_that_key_and_leave_the_tree_alone(folder):
    t = make(folder)
    before = len(t.patches)
    run(t, Reader.goto)
    run(t, Reader.find)
    assert t.patches[before:] == [
        ["send", {"key": "doc", "name": "goto", "data": {"page": 3, "rect": RECT}}],
        ["send", {"key": "doc", "name": "find", "data": {"text": "fox"}}],
    ]  # no set, insert or replace
    t.close()


def test_effects_refuse_bad_arguments_and_work_only_in_a_handler(folder):
    t = make(folder)
    bad: Any = "3"
    calls = (
        lambda s: pdf_goto("doc", 0),
        lambda s: pdf_goto("doc", bad),
        lambda s: pdf_goto("", 1),
        lambda s: pdf_goto("doc", 1, (1, 2, 3)),
        lambda s: pdf_goto("doc", 1, (0, 0, -1, 1)),
        lambda s: pdf_find("doc", ""),
        lambda s: pdf_find("doc", "x" * 500),
        lambda s: pdf_find(True, "x"),
    )
    for call in calls:
        run(t, call)
    assert len(t.toasts) == len(calls)
    assert not sends(t)
    t.close()
    with pytest.raises(RuntimeError, match="inside a handler"):
        pdf_goto("doc", 1)


# ---------------------------------------------------------------- the bundled lib


def test_pdfjs_files_are_bundled_with_their_record():
    lib = vendor.path("pdfjs")
    for name in ("pdf.min.mjs", "pdf.worker.min.mjs", "LICENSE", "SOURCE.txt"):
        assert (lib / name).is_file()
    assert "pdfjs" in vendor.LIBS
    record = (lib / "SOURCE.txt").read_text()
    for name in ("pdf.min.mjs", "pdf.worker.min.mjs"):
        assert hashlib.sha256((lib / name).read_bytes()).hexdigest() in record
    version = re.search(r"pdfjs-dist@(\d+\.\d+\.\d+)", record)
    assert version
    for name in ("pdf.min.mjs", "pdf.worker.min.mjs"):
        assert version[1] in (lib / name).read_text(encoding="utf-8")  # the record names the version the file is


def test_the_transports_tell_the_page_where_pdfjs_is():
    assert vendor.urls(lambda lib, folder: f"/v/{lib}")["pdfjs"] == "/v/pdfjs"


@pytest.fixture
def web_base(monkeypatch, folder):
    from ardor.transport import web

    monkeypatch.setenv("ARDOR_NO_BROWSER", "1")
    printed: list[str] = []
    monkeypatch.setattr("builtins.print", lambda *a, **k: printed.append(" ".join(map(str, a))))
    app = App(Reader(), lambda s: iter(()), media=[folder])
    thread = threading.Thread(target=web.run_web, args=(app,), kwargs={"smoke": 3}, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not printed and time.monotonic() < deadline:
        time.sleep(0.01)
    url = printed[0].split(" at ")[1]
    yield url.split("/#")[0], url.split("#token=")[1]
    thread.join(timeout=5)


def get(base: str, path: str, headers: dict[str, str] | None = None) -> tuple[int, dict[str, str], bytes]:
    url = urlsplit(base)
    conn = http.client.HTTPConnection(url.hostname or "127.0.0.1", url.port, timeout=5)
    conn.request("GET", path, headers=headers or {})
    reply = conn.getresponse()
    out = (reply.status, {k.lower(): v for k, v in reply.getheaders()}, reply.read())
    conn.close()
    return out


@pytest.mark.parametrize("name", ["pdf.min.mjs", "pdf.worker.min.mjs"])
def test_web_serves_the_pdfjs_modules_as_javascript(web_base, name):
    status, headers, body = get(web_base[0], f"/vendor/pdfjs/{name}")
    assert status == 200
    assert "javascript" in headers["content-type"]  # a module script needs a JavaScript type
    assert len(body) > 400_000


def test_web_serves_a_pdf_by_byte_range(web_base, folder):
    base, token = web_base
    file = folder / "a.pdf"
    size = file.stat().st_size
    path = WebTransport(token).media_url(file)
    status, headers, body = get(base, path, {"Range": "bytes=0-99"})
    assert (status, len(body)) == (206, 100)
    assert headers["content-range"] == f"bytes 0-99/{size}"
    assert headers["content-type"] == "application/pdf"
    assert body == file.read_bytes()[:100]
    status, _, body = get(base, path, {"Range": f"bytes={size - 20}-"})
    assert (status, body) == (206, file.read_bytes()[-20:])
    assert get(base, path)[0] == 200
    assert get(base, WebTransport("wrong").media_url(file))[0] == 403
