"""The Whiteboard page."""

from __future__ import annotations

from ardor import BoardView, Button, Card, Column, LineChart, Row, Text, Whiteboard

from ...components import demo, page
from ...registry import docs
from .state import WhiteboardState

TRAFFIC = {"Visits": (320, 410, 380, 520, 480, 610, 590, 720)}
BOARD = 60  # rem: a board needs room for its bars
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun", "Mon")


def board_basic(s):
    yield Whiteboard(WhiteboardState.shapes, height="26rem", key="wb-main")
    with Row(justify="between"):
        yield Text(f"{len(s.whiteboard.shapes)} shape(s) in the state", muted=True, size="sm")
        with Row(gap=2):
            yield Button("Reset", variant="outline", size="sm", on_click=WhiteboardState.reset)
            yield Button("Clear", variant="outline", size="sm", on_click=WhiteboardState.clear)


def board_diagrams(s):
    with Column(gap=3):
        yield Whiteboard(WhiteboardState.flow, height="24rem", label="Flowchart", key="wb-flow")
        yield Whiteboard(WhiteboardState.mind, height="24rem", label="Mind map", key="wb-mind")


def board_wireframe(s):
    yield Whiteboard(WhiteboardState.screens, height="31rem", label="Wireframe", key="wb-screens")


def board_content(s):
    yield Whiteboard(
        WhiteboardState.content,
        LineChart(TRAFFIC, DAYS, label="Visits this week", key="chart"),
        Card(
            Text(f"Clicked {s.whiteboard.count} times"),
            Button("Add one", on_click=WhiteboardState.bump),
            title="Counter",
            key="counter",
        ),
        on_open=WhiteboardState.open_file,
        height="34rem",
        label="Content board",
        key="wb-content",
    )
    yield Text(s.whiteboard.opened, muted=True, size="sm")


def board_events(s):
    board = s.whiteboard
    yield Whiteboard(
        WhiteboardState.mapped,
        on_select=WhiteboardState.select,
        on_view=WhiteboardState.look,
        on_edit=WhiteboardState.edit,
        view=BoardView(-40, -40, 0.8),
        height="22rem",
        label="Board that tells the app",
        key="wb-events",
    )
    with Row(gap=2, wrap=True):
        for shape in board.mapped[:4]:
            name = shape.text or shape.type
            yield Button(name, variant="outline", size="sm", on_click=WhiteboardState.go, value=shape.id, key=shape.id)
    state = "Editing" if board.editing else "Idle"
    chosen = ", ".join(board.chosen) or "nothing"
    yield Text(f"{state}. Selected: {chosen}. Zoom {board.zoom:.0%}.", muted=True, size="sm")


def board_versions(s):
    yield Whiteboard(WhiteboardState.sketch, height="18rem", label="Board with versions", key="wb-draft")
    with Row(gap=2):
        yield Button("Save version", size="sm", on_click=WhiteboardState.save_version)
    for index, version in enumerate(s.whiteboard.versions):
        with Row(justify="between"):
            yield Text(f"{version.when}: {len(version.shapes)} shapes", size="sm", key=f"v-{index}")
            yield Button("Restore", variant="outline", size="sm", on_click=WhiteboardState.restore, value=index)


def board_export(s):
    yield Whiteboard(WhiteboardState.export_board, height="18rem", label="Board to export", key="wb-export")
    with Row(gap=2, wrap=True):
        yield Button("SVG", icon="download", variant="outline", size="sm", on_click=WhiteboardState.export_svg)
        yield Button("PNG", icon="download", variant="outline", size="sm", on_click=WhiteboardState.export_png)
        yield Button("PDF", icon="download", variant="outline", size="sm", on_click=WhiteboardState.export_pdf)
        yield Button(
            "JSON Canvas", icon="download", variant="outline", size="sm", on_click=WhiteboardState.export_canvas
        )
        yield Button("Import JSON Canvas", icon="upload", size="sm", on_click=WhiteboardState.import_canvas)


def board_readonly(s):
    yield Whiteboard(s.whiteboard.shapes, readonly=True, grid=False, height="15rem", label="Read-only board")


@docs("board", "Whiteboard")
def whiteboard(s):
    yield page(
        "Whiteboard",
        "An infinite whiteboard: shapes, connectors, freehand, text, notes, frames, images, Markdown, file cards and "
        "any component. Pan and zoom are local to the page; the shapes go to the state when you release the pointer.",
        demo(
            board_basic,
            "Board",
            "Top bar: V selects, H is the hand, R rectangle, O ellipse, D diamond, L line, A arrow, P pen, "
            "T text, N note, F frame, M Markdown, E eraser. Ctrl+wheel zooms at the cursor; the hand, Space+drag or "
            "the middle button pan. Arrows move (Shift = more), Delete removes, Ctrl+D duplicates, Ctrl+A selects all, "
            "Ctrl+Z undoes, Ctrl+Shift+Z redoes. Ctrl+G groups, Ctrl+Shift+G ungroups; `]` and `[` move a layer "
            "(with Ctrl, to the front or back). Paste or drop an image to add it. The layers button lists the shapes "
            "with a lock and an eye on each.",
            width=BOARD,
        ),
        demo(
            board_diagrams,
            "Diagrams",
            "A line or an arrow attaches its ends to shapes: drag an end onto a shape and it snaps; move or resize "
            "the shape and the connector follows. Both boards are built from data (`start` and `end` are ids).",
            width=BOARD,
        ),
        demo(
            board_wireframe,
            "Wireframe",
            "A `frame` is a titled rectangle behind the others. Move one and what is inside it goes along.",
            width=BOARD,
        ),
        demo(
            board_content,
            "Content",
            "`embed` shapes show the child with the same `key`: a chart and a counter that stay interactive. "
            "A `markdown` shape is rendered by Python, an `image` holds a `data:` URL and a `file` card calls "
            "`on_open` when double-clicked.",
            width=BOARD,
        ),
        demo(
            board_events,
            "Events",
            "`on_select` gets the ids of the selected shapes, `on_view` the `BoardView` when a pan or a zoom ends and "
            "`on_edit` tells when an edit opens and ends. The buttons call `whiteboard_goto`, which selects a shape "
            "and centers the board on it.",
            width=BOARD,
        ),
        demo(
            board_versions,
            "Versions",
            "The shapes are plain state, so history is yours: save the tuple to a list and restore one from it.",
            width=BOARD,
        ),
        demo(
            board_export,
            "Export",
            "`shapes_to_svg` writes an SVG. The PNG button calls the `export_png` effect: the page draws the board on "
            "a canvas, so it works in every mode (native asks where to save, `--web` downloads it). `shapes_to_png` "
            "and `shapes_to_pdf` draw with Qt instead, so they need native mode on Linux and raise `RuntimeError` "
            "elsewhere. `shapes_to_canvas` writes JSON Canvas (the toast lists what it cannot hold, "
            "`canvas_losses`) and `canvas_to_shapes` reads one back. The other buttons open the native file "
            "dialogs.",
            width=BOARD,
        ),
        demo(
            board_readonly,
            "Read-only",
            "`readonly=True` allows only pan and zoom; this one mirrors the board above.",
            width=BOARD,
        ),
        props={
            "shapes": "Tuple of `Shape` (a state field, which writes itself) or a fixed value with `on_change`.",
            "*children": "Components drawn inside the `embed` shapes: the child with the shape's `embed` as its `key`.",
            "on_change": "Handler `(state, shapes)` with the whole validated list, on pointer release (the page sends "
            "only what changed).",
            "on_open": "Handler `(state, shape)` for a double-clicked `file` card.",
            "on_select": "Handler `(state, ids)` with the selected ids in board order, when a click or a drag ends.",
            "on_view": "Handler `(state, view)` with a `BoardView(x, y, zoom)`, when a pan or a zoom ends.",
            "on_edit": "Handler `(state, editing)`: `True` when a text opens or the pointer goes down on the board, "
            "`False` when it ends. A pan is no edit.",
            "view": "The `BoardView` the board starts with: the point at the top left corner and the zoom.",
            "whiteboard_goto": "`whiteboard_goto(key, shape_id)`, in a handler, selects a shape and centers on it.",
            "tool": "Initial tool: select, hand, rect, ellipse, diamond, line, arrow, pen, text, note, frame, "
            "markdown, eraser.",
            "readonly": "`True` allows only pan and zoom.",
            "grid": "`False` removes the dot grid.",
            "height": "Board height.",
            "label": "Board name for screen readers.",
            "snap_connectors": "`snap_connectors(shapes)` puts the attached ends of connectors on the border of their "
            "shapes, for boards written in code.",
        },
        also=(
            "Shape",
            "BoardView",
            "whiteboard_goto",
            "snap_connectors",
            "shapes_to_svg",
            "export_png",
            "shapes_to_png",
            "shapes_to_pdf",
            "shapes_to_canvas",
            "canvas_to_shapes",
            "canvas_losses",
        ),
    )
