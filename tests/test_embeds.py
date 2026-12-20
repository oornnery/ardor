import sys
import threading
import time
import urllib.error
import urllib.request

import ardor_leaflet
import ardor_mermaid
import pytest

from ardor import App, Button, Map, Markdown, Marker, Mermaid, State
from ardor.testing import Tester


class Demo(State):
    point: tuple[float, float] | None = None
    picked: str = ""
    zoom: int = 13

    def pick(self, point: tuple[float, float]) -> None:
        self.point = point

    def pick_marker(self, marker: Marker) -> None:
        self.picked = marker.label

    def zoom_in(self) -> None:
        self.zoom += 1


def make() -> Tester:
    def view(s: Demo):
        yield Map(
            (-23.5, -46.6),
            s.zoom,
            [Marker(-23.5, -46.6, "A"), (-23.6, -46.7)],
            key="map",
            on_click=Demo.pick,
            on_marker=Demo.pick_marker,
        )
        yield Button("Mais zoom", on_click=Demo.zoom_in)

    return Tester(App(Demo(), view))


def test_map_events_return_point_and_marker():
    t = make()
    t.send("map", "click", [-23.55, -46.63])
    assert t.state.point == (-23.55, -46.63)
    t.send("map", "marker", 0)
    assert t.state.picked == "A"
    t.send("map", "click", ["x", 1])  # dado inválido da página chega como None, nunca como lixo
    assert t.state.point is None


def test_map_zoom_updates_by_patch_not_replace():
    t = make()
    t.patches.clear()
    t.click("Mais zoom")
    assert [p[0] for p in t.patches] == ["set"]
    assert t.patches[0][2:] == ["zoom", 14]


def test_map_rejects_bad_input():
    with pytest.raises(ValueError, match="latitude"):
        Map(center=(91, 0))
    with pytest.raises(ValueError, match="zoom"):
        Map(zoom=40)
    with pytest.raises(ValueError, match="número"):
        Map(markers=[("a", "b")])


def test_map_props_are_plain_json():
    props = Map((1, 2), 5, [(3, 4, "x"), Marker(5, 6)]).props
    assert props["center"] == (1.0, 2.0)
    assert props["markers"] == (Marker(3.0, 4.0, "x"), Marker(5.0, 6.0, ""))


def test_markdown_mermaid_block_becomes_a_diagram_placeholder():
    html = Markdown('```mermaid\ngraph TD; A-->"B"\n```').props["html"]
    assert 'class="ui-mermaid"' in html
    assert 'data-mermaid="graph TD; A--&gt;&quot;B&quot;"' in html
    assert "ui-code-block" not in html


def test_mermaid_keeps_code_and_label():
    assert Mermaid("graph TD; A-->B", label="x").props == {"code": "graph TD; A-->B", "label": "x"}


@pytest.fixture
def web_base(monkeypatch):
    from ardor.transport import web

    monkeypatch.setenv("ARDOR_NO_BROWSER", "1")
    printed: list[str] = []
    monkeypatch.setattr("builtins.print", lambda *a, **k: printed.append(" ".join(map(str, a))))
    app = App(Demo(), lambda s: iter(()))
    thread = threading.Thread(target=web.run_web, args=(app,), kwargs={"smoke": 3}, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10  # runner lento demora a subir o servidor
    while not printed and time.monotonic() < deadline:
        time.sleep(0.01)
    yield printed[0].split(" em ")[1].split("/#")[0]
    thread.join(timeout=5)


def get(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=3) as r:  # noqa: S310  127.0.0.1 do teste
        return r.read()


def test_web_serves_extras_and_nothing_outside_their_folders(web_base):
    assert get(f"{web_base}/vendor/leaflet/leaflet.js").startswith(b"/* @preserve")
    assert get(f"{web_base}/vendor/leaflet/images/marker-icon.png")[:4] == b"\x89PNG"
    assert len(get(f"{web_base}/vendor/mermaid/mermaid.min.js")) > 1_000_000
    bad = (
        "/vendor/leaflet/../../../../pyproject.toml",
        "/vendor/leaflet/%2e%2e/__init__.py",
        "/vendor/leaflet/../__init__.py",
        "/vendor/nope/x.js",
        "/vendor/leaflet/nope.js",
        "/vendor/mermaid.min.js",
    )
    for path in bad:
        with pytest.raises(urllib.error.HTTPError):
            get(web_base + path)


def test_mount_tells_the_page_where_each_extra_lives():
    from ardor.transport.web import WebTransport

    web = WebTransport()
    web.send({"op": "mount"})
    sent = web.outbox.get()
    assert sent is not None
    assert sent["vendor"] == {"mermaid": "vendor/mermaid", "leaflet": "vendor/leaflet"}


def test_extra_packages_expose_their_files():
    assert (ardor_mermaid.PATH / "mermaid.min.js").is_file()
    for name in ("leaflet.js", "leaflet.css", "images/marker-icon.png"):
        assert (ardor_leaflet.PATH / name).is_file()


@pytest.mark.parametrize(
    ("module", "make", "extra"),
    [("ardor_mermaid", lambda: Mermaid("graph TD"), "mermaid"), ("ardor_leaflet", Map, "map")],
)
def test_missing_extra_fails_with_the_install_command(monkeypatch, module, make, extra):
    monkeypatch.setitem(sys.modules, module, None)  # None em sys.modules: o import falha, como sem o pacote
    with pytest.raises(ImportError, match=rf"pip install 'pyardor\[{extra}\]'"):
        make()
