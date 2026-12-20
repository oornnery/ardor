"""The page never downloads icons.json: each icon's SVG goes in the props of the node that uses it."""

from ardor import Button
from ardor.transport import native, web


def test_node_carries_only_its_icon() -> None:
    props = Button("x", icon="server").to_json()["p"]
    assert "<path" in props["icon"] or "<rect" in props["icon"] or "<circle" in props["icon"]


def test_renderer_does_not_fetch_icons_json() -> None:
    from pathlib import Path

    static = Path(native.STATIC)
    assert web.STATIC == native.STATIC
    assert "icons.json" not in (static / "renderer.js").read_text(encoding="utf-8")
    assert "icons.json" not in (static / "index.html").read_text(encoding="utf-8")
