"""Whiteboard export (SVG) and JSON Canvas import/export."""

import re
from typing import Any, cast
from xml.parsers import expat

import pytest

from ardor.components.whiteboard.canvas import canvas_losses, canvas_to_shapes, shapes_to_canvas
from ardor.components.whiteboard.svg import shapes_to_svg
from ardor.components.whiteboard.whiteboard import MAX_COORD, MAX_SHAPES, MAX_TEXT, SHAPE_TYPES, Shape, ShapeType

NEW_TYPES = pytest.mark.skipif("markdown" not in SHAPE_TYPES, reason="new shape types not landed yet")
PNG = "data:image/png;base64,iVBORw0KGgo="


def mk(id: str, type: str, **kw: Any) -> Shape:
    """A Shape with only the fields this version of the class has."""
    known = Shape.__dataclass_fields__
    return Shape(id=id, type=cast(ShapeType, type), **{k: v for k, v in kw.items() if k in known})


def parse(svg: str) -> str:
    """Fails when the SVG is not well-formed XML; returns it."""
    expat.ParserCreate().Parse(svg, True)
    return svg


def viewbox(svg: str) -> str:
    found = re.search(r'viewBox="([^"]*)"', parse(svg))
    assert found
    return found.group(1)


def force(shape: Shape, **values: str) -> Shape:
    """Set fields past the validation, as a hostile caller would."""
    for name, value in values.items():
        object.__setattr__(shape, name, value)
    return shape


def flowchart() -> list[Shape]:
    return [
        mk("a", "rect", x=0, y=0, w=100, h=50, text="Start", color="success"),
        mk("b", "diamond", x=200, y=0, w=100, h=80, text="Ok?"),
        mk("c", "arrow", x=50, y=25, w=200, h=15, start="a", end="b", text="go"),
        mk("d", "pen", x=0, y=200, points=((0, 0), (10, 10))),
    ]


def test_svg_of_empty_board_is_valid() -> None:
    assert viewbox(shapes_to_svg([])) == "-16 -16 32 32"


def test_svg_viewbox_is_bounding_box_plus_padding() -> None:
    shapes = [mk("a", "rect", x=10, y=20, w=100, h=50), mk("b", "line", x=0, y=0, w=-30, h=40)]
    assert viewbox(shapes_to_svg(shapes, padding=10)) == "-40 -10 160 90"


def test_svg_bounds_include_pen_points() -> None:
    svg = shapes_to_svg([mk("p", "pen", x=5, y=5, points=((0, 0), (50, 20)))], padding=0)
    assert viewbox(svg) == "5 5 50 20"


@pytest.mark.parametrize("type", ["rect", "ellipse", "diamond", "line", "arrow", "pen", "text", "note"])
def test_svg_draws_each_shape_type(type: str) -> None:
    shape = mk("s", type, x=0, y=0, w=80, h=40, text="hi", points=((0, 0), (5, 5)) if type == "pen" else ())
    body = shapes_to_svg([shape])
    assert re.search(r"<(rect|ellipse|polygon|line|path|text)\b", body.split("</rect>")[-1] or body)
    if type not in ("line", "arrow", "pen"):
        assert ">hi<" in body


def test_svg_arrow_has_a_head_and_line_does_not() -> None:
    assert shapes_to_svg([mk("s", "arrow", w=50, h=0)]).count("<path") == 1
    assert "<path" not in shapes_to_svg([mk("s", "line", w=50, h=0)])


def test_svg_skips_hidden_shapes() -> None:
    hidden = mk("h", "rect", w=10, h=10, text="secret", hidden=True)
    if not hasattr(hidden, "hidden"):
        pytest.skip("hidden not landed yet")
    assert "secret" not in shapes_to_svg([hidden, mk("v", "rect", w=10, h=10)])


def test_svg_uses_concrete_colours_per_theme() -> None:
    shapes = [mk("a", "rect", w=10, h=10, color="primary")]
    light, dark = shapes_to_svg(shapes), shapes_to_svg(shapes, theme="dark")
    assert not re.search(r"var\(|oklch", light + dark)
    assert 'fill="#ffffff"' in light
    assert 'fill="#0a0a0a"' in dark


def test_svg_without_background_has_no_backdrop() -> None:
    assert shapes_to_svg([], background=False).count("<rect") == 0


def test_svg_rejects_unknown_theme() -> None:
    with pytest.raises(ValueError, match="theme"):
        shapes_to_svg([], theme="neon")


def test_svg_wraps_long_text() -> None:
    svg = shapes_to_svg([mk("n", "note", w=100, h=200, text="word " * 30)])
    assert svg.count("<text") > 3


HOSTILE = '"><script>alert(1)</script><img onerror=alert(1) src=x>'


def test_svg_hostile_strings_are_escaped() -> None:
    shapes = [
        mk("x", "rect", w=50, h=50, text=HOSTILE),
        mk("t", "text", w=50, h=50, text="javascript:alert(1) onclick=x"),
        mk(HOSTILE[:60], "note", w=50, h=50, text="<b>&"),
    ]
    for kind in ("image", "embed", "file", "frame", "markdown"):
        if kind in SHAPE_TYPES:
            shapes.append(
                force(mk(f"k{kind}", kind, w=50, h=50, text=HOSTILE), src="javascript:alert(1)", embed=HOSTILE)
            )
            shapes.append(force(mk(f"j{kind}", kind, w=50, h=50, text=HOSTILE), src=f'{PNG}"onload="x', embed=HOSTILE))
    svg = shapes_to_svg(shapes)
    tags: list[str] = []
    attrs: dict[str, str] = {}
    parser = expat.ParserCreate()
    parser.StartElementHandler = lambda name, a: (tags.append(name), attrs.update(a))
    parser.Parse(svg, True)  # also fails when not well-formed
    assert "script" not in tags
    assert not [name for name in attrs if name.lower().startswith("on")]
    assert not [v for v in attrs.values() if "javascript:" in v.lower()]
    assert "<script" not in svg  # hostile text is only ever escaped text


@NEW_TYPES
def test_svg_image_only_for_safe_sources() -> None:
    ok = mk("i", "image", w=40, h=40, src=PNG)
    web = mk("w", "image", w=40, h=40, src="https://example.com/a.png")
    sources = ["file:///etc/passwd", "a.png", "data:text/html,x"]
    bad = [force(mk(f"b{i}", "image", w=40, h=40), src=src) for i, src in enumerate(sources)]
    assert shapes_to_svg([ok, web]).count("<image") == 2
    assert "<image" not in shapes_to_svg(bad)


@NEW_TYPES
def test_svg_embed_file_frame_markdown() -> None:
    shapes = [
        mk("e", "embed", w=100, h=60, embed="chart-1"),
        mk("f", "file", w=200, h=40, text="notes.pdf"),
        mk("r", "frame", x=0, y=100, w=200, h=100, text="Group"),
        mk("m", "markdown", x=0, y=300, w=200, h=100, text="# Title"),
    ]
    svg = shapes_to_svg(shapes)
    assert all(part in svg for part in ("stroke-dasharray", "chart-1", "notes.pdf", "Group", "# Title"))


def test_canvas_exports_a_small_flowchart() -> None:
    canvas = shapes_to_canvas(flowchart())
    assert [n["id"] for n in canvas["nodes"]] == ["a", "b"]
    assert canvas["nodes"][0] == {
        "id": "a", "type": "text", "x": 0, "y": 0, "width": 100, "height": 50, "text": "Start", "color": "4",
    }  # fmt: skip
    edge = canvas["edges"][0]
    assert (edge["fromNode"], edge["toNode"], edge["toEnd"], edge["label"]) == ("a", "b", "arrow", "go")


def test_canvas_reports_what_it_loses() -> None:
    lost = canvas_losses([*flowchart(), mk("l", "line", w=5, h=5)])
    assert [s.id for s in lost] == ["d", "l"]


@NEW_TYPES
def test_canvas_losses_cover_embeds_data_images_and_hidden() -> None:
    shapes = [
        mk("e", "embed", w=9, h=9),
        mk("i", "image", w=9, h=9, src=PNG),
        mk("w", "image", w=9, h=9, src="https://example.com/a.png"),
        mk("h", "rect", w=9, h=9, hidden=True),
    ]
    assert [s.id for s in canvas_losses(shapes)] == ["e", "i", "h"]
    assert shapes_to_canvas(shapes)["nodes"] == [
        {"id": "w", "type": "link", "x": 0, "y": 0, "width": 9, "height": 9, "url": "https://example.com/a.png"}
    ]


@NEW_TYPES
def test_canvas_round_trip_keeps_geometry_text_and_connections() -> None:
    shapes = [
        mk("a", "rect", x=10, y=20, w=100, h=50, text="One", color="info"),
        mk("f", "frame", x=-5, y=-5, w=400, h=300, text="Box"),
        mk("n", "file", x=300, y=40, w=120, h=60, text="docs/a.md"),
        mk("c", "arrow", w=1, h=1, start="a", end="n", text="to"),
        mk("l", "line", w=1, h=1, start="n", end="a"),
    ]
    back = {s.id: s for s in canvas_to_shapes(shapes_to_canvas(shapes))}
    assert [back[k].type for k in "afn"] == ["markdown", "frame", "file"]
    assert [(back[k].x, back[k].y, back[k].w, back[k].h) for k in "afn"] == [
        (10, 20, 100, 50), (-5, -5, 400, 300), (300, 40, 120, 60),
    ]  # fmt: skip
    assert (back["a"].text, back["f"].text, back["n"].text) == ("One", "Box", "docs/a.md")
    assert back["a"].color == "info"
    assert (back["c"].type, back["c"].start, back["c"].end, back["c"].text) == ("arrow", "a", "n", "to")
    assert [back["c"].x, back["c"].y, back["c"].w, back["c"].h] == [60, 45, 300, 25]
    assert back["l"].type == "line"


SAMPLE = {
    "nodes": [
        {"id": "1", "type": "text", "x": 0, "y": 0, "width": 250, "height": 60, "text": "# Hello", "color": "#ff0000"},
        {"id": "2", "type": "file", "x": 400, "y": 0, "width": 250, "height": 60, "file": "a/b.md", "subpath": "#x"},
        {"id": "3", "type": "link", "x": 0, "y": 200, "width": 250, "height": 60, "url": "https://obsidian.md"},
        {"id": "4", "type": "group", "x": -20, "y": -20, "width": 700, "height": 300, "label": "All"},
        {"id": "5", "type": "future", "x": 0, "y": 0, "width": 1, "height": 1},
    ],
    "edges": [
        {"id": "e1", "fromNode": "1", "toNode": "2", "fromSide": "right", "toSide": "left", "label": "next"},
        {"id": "e2", "fromNode": "1", "toNode": "3", "toEnd": "none"},
        {"id": "e3", "fromNode": "1", "toNode": "5"},
    ],
}


@NEW_TYPES
def test_canvas_import_hand_written_sample() -> None:
    shapes = {s.id: s for s in canvas_to_shapes(SAMPLE)}
    assert sorted(shapes) == ["1", "2", "3", "4", "e1", "e2"]  # unknown node and its edge skipped
    assert (shapes["3"].type, shapes["3"].text) == ("file", "https://obsidian.md")
    assert (shapes["4"].type, shapes["4"].text) == ("frame", "All")
    assert (shapes["e1"].type, shapes["e1"].text, shapes["e2"].type) == ("arrow", "next", "line")
    assert (shapes["e1"].start, shapes["e1"].end) == ("1", "2")


def test_canvas_import_empty_documents() -> None:
    assert canvas_to_shapes({}) == ()
    assert canvas_to_shapes({"nodes": [], "edges": []}) == ()


def test_canvas_import_dedupes_and_trims_ids() -> None:
    node = {"type": "file", "x": 0, "y": 0, "width": 1, "height": 1, "file": "f"}
    nodes = [{"id": "dup", **node}, {"id": "dup", **node}, {"id": "x" * 300, **node}]
    ids = [s.id for s in canvas_to_shapes({"nodes": nodes})]
    assert (ids[:2], len(ids[2]), len(set(ids))) == (["dup", "dup-2"], 64, 3)


def good(**kw) -> dict:
    return {"id": "n", "type": "file", "x": 0, "y": 0, "width": 10, "height": 10, "file": "f", **kw}


@pytest.mark.parametrize(
    "data",
    [
        [],
        "x",
        {"nodes": "x"},
        {"nodes": [1]},
        {"edges": {}},
        {"nodes": [good(id=5)]},
        {"nodes": [good(id="")]},
        {"nodes": [good(type=3)]},
        {"nodes": [good(x="1")]},
        {"nodes": [good(x=True)]},
        {"nodes": [good(x=float("nan"))]},
        {"nodes": [good(y=float("inf"))]},
        {"nodes": [good(width=MAX_COORD + 1)]},
        {"nodes": [good(x=10**400)]},
        {"nodes": [good(width=-1)]},
        {"nodes": [good(height=None)]},
        {"nodes": [good(file=None)]},
        {"nodes": [good(file="x" * 10_000_000)]},
        {"nodes": [good(type="text", text="x" * (MAX_TEXT + 1))]},
        {"nodes": [good(color="9")]},
        {"nodes": [good(color=["1"])]},
        {"nodes": [good()], "edges": [{"id": "e", "fromNode": "n", "toNode": 3}]},
        {"nodes": [good()], "edges": [{"id": "e", "fromNode": "n", "toNode": "n", "toEnd": "dot"}]},
        {"nodes": [good()], "edges": [{"id": "e", "fromNode": "n", "toNode": "n", "fromSide": "up"}]},
        {"nodes": [good()], "edges": [{"id": "e", "fromNode": "n", "toNode": "n", "label": "x" * 10_000_000}]},
        {"nodes": [good(id=str(i)) for i in range(MAX_SHAPES + 1)]},
    ],
)
def test_canvas_import_rejects_bad_input(data: object) -> None:
    with pytest.raises(ValueError, match=r"\w"):
        canvas_to_shapes(data)


def test_svg_example_file(tmp_path) -> None:
    out = tmp_path / "board.svg"
    out.write_text(shapes_to_svg(flowchart(), theme="dark"))
    parse(out.read_text())
