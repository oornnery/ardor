"""Whiteboard: connectors, groups, layers, images, Markdown, file cards and embedded components, validated in Python."""

from typing import Any

import pytest

from ardor import App, Shape, State, Text, Whiteboard, snap_connectors
from ardor.components.whiteboard.whiteboard import MAX_HELD_SRC, MAX_ID, MAX_SRC, MAX_TOTAL_SRC
from ardor.testing import Tester

from .wire import wire

PNG = "data:image/png;base64,iVBORw0KGgo="
BOX = {"id": "a", "type": "rect", "x": 0, "y": 0, "w": 100, "h": 50}
ARROW = {"id": "l", "type": "arrow", "x": 0, "y": 0, "w": 10, "h": 0, "start": "a", "end": "b"}
TWO = [BOX, {**BOX, "id": "b", "x": 300}, ARROW]


class Board(State):
    shapes: tuple[Shape, ...] = (
        Shape("file", "file", text="notes.txt"),
        Shape("box", "rect"),
        Shape("md", "markdown", text="# Title\n\n<script>alert(1)</script> **bold**"),
    )
    opened: tuple[str, ...] = ()

    def opened_file(self, shape: Shape) -> None:
        self.opened = (*self.opened, shape.id)


def view(s: Board):
    yield Whiteboard(Board.shapes, Text("chart here", key="chart"), on_open=Board.opened_file, key="wb")
    yield Whiteboard(s.shapes, key="plain")


def make() -> Tester:
    return Tester(App(Board(), view))


def sent(t: Tester, data) -> None:
    t.send("wb", "change", wire(data))


def test_new_fields_keep_old_data_valid():
    shape = Shape("a", "rect")
    assert (shape.src, shape.start, shape.end, shape.group, shape.embed) == ("", "", "", "", "")
    assert (shape.locked, shape.hidden) == (False, False)
    t = make()
    sent(t, [BOX])
    assert t.state.shapes == (Shape("a", "rect", 0, 0, 100, 50),)


def test_new_fields_reach_the_page():
    node = Whiteboard((Shape("a", "rect", group="g", locked=True, hidden=True),))
    assert (node.props["shapes"][0]["group"], node.props["shapes"][0]["locked"]) == ("g", True)
    assert node.props["shapes"][0]["hidden"] is True


@pytest.mark.parametrize(
    "bad",
    [
        {"src": PNG},  # only an image has a src
        {"type": "image", "src": "javascript:alert(1)"},
        {"type": "image", "src": "ftp://example.com/a.png"},
        {"type": "image", "src": "http://127.0.0.1/a.png"},
        {"type": "image", "src": "http://localhost/a.png"},
        {"type": "image", "src": "data:text/html;base64,PHNjcmlwdD4="},
        {"type": "image", "src": 5},
        {"type": "image", "src": "data:image/png;base64," + "A" * MAX_HELD_SRC},
        {"start": "b"},  # only a line or an arrow has ends
        {"type": "line", "start": 5},
        {"type": "line", "end": "x" * (MAX_ID + 1)},
        {"group": 3},
        {"group": "g" * (MAX_ID + 1)},
        {"embed": "chart"},  # only an embed names a component
        {"type": "embed", "embed": "bad\nkey"},
        {"type": "embed", "embed": "k" * 65},
        {"locked": 1},
        {"hidden": "no"},
    ],
)
def test_bad_new_fields_are_refused_with_the_value_in_the_message(bad):
    fields: dict[str, Any] = {"id": "a", "type": "rect", **bad}
    with pytest.raises(ValueError, match=r"src|start|end|group|embed|locked|hidden"):
        Shape(**fields)
    t = make()
    before = t.state.shapes
    sent(t, [{**BOX, **bad}])
    assert t.state.shapes == before


def test_image_src_is_checked_like_image():
    for src in (PNG, "https://example.com/a.png", "/media?token=t&path=%2Fa.png", "data:image/svg+xml;utf8,<svg/>"):
        assert Shape("i", "image", src=src).src == src
    with pytest.raises(ValueError, match="got 'javascript:alert"):
        Shape("i", "image", src="javascript:alert(1)")


def test_total_image_data_is_capped():
    near = "data:image/png;base64," + "A" * (MAX_SRC - 100)
    pics = [{"id": f"i{n}", "type": "image", "src": near} for n in range(MAX_TOTAL_SRC // len(near) + 1)]
    t = make()
    before = t.state.shapes
    sent(t, pics)
    assert t.state.shapes == before


def test_connector_ends_that_point_at_nothing_are_cleared():
    t = make()
    sent(t, TWO)
    assert (t.state.shapes[2].start, t.state.shapes[2].end) == ("a", "b")
    sent(t, [BOX, ARROW])  # "b" was deleted
    assert (t.state.shapes[1].start, t.state.shapes[1].end) == ("a", "")
    sent(t, [{**ARROW, "start": "l", "end": "l"}])  # itself
    assert (t.state.shapes[0].start, t.state.shapes[0].end) == ("", "")


def test_a_connector_cannot_attach_to_a_line_or_a_stroke():
    t = make()
    other = {**ARROW, "id": "m", "start": "", "end": ""}
    sent(t, [BOX, other, {**ARROW, "start": "a", "end": "m"}])
    assert t.state.shapes[2].end == ""


def test_snap_connectors_puts_the_ends_on_the_borders():
    left, right = Shape("a", "rect", 0, 0, 100, 50), Shape("b", "rect", 300, 0, 100, 50)
    arrow = Shape("l", "arrow", start="a", end="b")
    line = snap_connectors((left, right, arrow))[2]
    assert (line.x, line.y, line.w, line.h) == (100, 25, 200, 0)
    free = snap_connectors((left, Shape("l", "arrow", 500, 25, 0, 0, start="a")))[1]
    assert (free.x, free.w) == (100, 400)  # the other end stays where it was
    ball = snap_connectors((Shape("e", "ellipse", 0, 0, 100, 100), Shape("l", "line", 300, 50, 0, 0, start="e")))[1]
    assert (ball.x, ball.y) == (100, 50)
    assert snap_connectors((left,)) == (left,)


def test_groups_locked_and_hidden_travel_with_the_shape():
    t = make()
    sent(t, [{**BOX, "group": "g", "locked": True}, {**BOX, "id": "b", "group": "g", "hidden": True}])
    assert [(s.group, s.locked, s.hidden) for s in t.state.shapes] == [("g", True, False), ("g", False, True)]


def test_on_open_gets_the_file_shape_only_for_a_file_on_the_board():
    t = make()
    t.send("wb", "open", "file")
    assert t.state.opened == ("file",)
    for bad in ("box", "nope", 3, None, ["file"], {"id": "file"}):
        t.send("wb", "open", bad)
    assert t.state.opened == ("file",)  # a rectangle, a missing id and odd data change nothing


def test_open_event_exists_only_with_on_open():
    t = make()
    assert "open" in t.find("wb").events
    assert "open" not in t.find("plain").events


def test_markdown_is_rendered_by_python_and_sanitized():
    html = make().find("wb").props["html"]
    assert set(html) == {"md"}
    assert "<h1>Title</h1>" in html["md"]
    assert "<strong>bold</strong>" in html["md"]
    assert "<script>" not in html["md"]
    assert "&lt;script&gt;" in html["md"]


def test_markdown_html_follows_the_edited_source():
    t = make()
    box = {"id": "md", "type": "markdown", "text": "## Two"}
    sent(t, [box])
    assert t.find("wb").props["html"] == {"md": "<h2>Two</h2>"}
    sent(t, [])
    assert "html" not in t.find("wb").props


def test_children_are_the_embedded_components_and_need_a_key():
    node = make().find("wb")
    assert [c.key for c in node.children] == ["chart"]
    with pytest.raises(ValueError, match="key"):
        Whiteboard((), Text("no key"))


def test_embed_shape_names_its_child():
    shape = Shape("e", "embed", 0, 0, 200, 100, embed="chart")
    node = Whiteboard((shape,), Text("x", key="chart"))
    assert node.props["shapes"][0]["embed"] == "chart"
    assert node.children[0].key == "chart"
    assert Whiteboard((Shape("e", "embed", embed="unknown"),)).props["shapes"][0]["embed"] == "unknown"  # a placeholder
