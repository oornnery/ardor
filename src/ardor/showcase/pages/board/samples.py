"""Sample data of the board pages."""

from __future__ import annotations

import base64
from typing import Any

from ardor import KanbanCard, KanbanColumn, Shape, snap_connectors
from ardor.components.whiteboard import ShapeType

SPRINT = (
    KanbanColumn(
        "todo",
        "To do",
        (
            KanbanCard("t1", "Design the login screen", "Sketch in Figma, with the error state.", "Design", "info"),
            KanbanCard("t2", "Migrate the orders table", "New indexes and backfill.", "Database", "outline"),
            KanbanCard("t3", "Write the getting started guide"),
        ),
    ),
    KanbanColumn(
        "doing",
        "In progress",
        (KanbanCard("d1", "Payments API", "Webhook and signature check.", "Urgent", "destructive"),),
    ),
    KanbanColumn(
        "done",
        "Done",
        (
            KanbanCard("f1", "Set up CI", "Python and OS matrix.", "Ready", "success"),
            KanbanCard("f2", "Dark theme"),
        ),
    ),
)

DRAWING = snap_connectors(
    (
        Shape("idea", "note", 120, 110, 170, 110, text="Idea: a whiteboard\nto think out loud", color="warning"),
        Shape("a", "rect", 380, 120, 150, 70, text="Input", color="primary", fill=True, group="form"),
        Shape("b", "diamond", 600, 100, 150, 110, text="Valid?", color="info", group="form"),
        Shape("c", "ellipse", 840, 120, 130, 70, text="Save", color="success", fill=True),
        Shape("d", "rect", 600, 300, 150, 70, text="Error", color="destructive"),
        Shape("l1", "arrow", start="a", end="b"),
        Shape("l2", "arrow", start="b", end="c", color="success"),
        Shape("l3", "arrow", start="b", end="d", color="destructive"),
        Shape("t", "text", 380, 320, 190, 42, text="Drag, resize,\ndouble-click to edit."),
        Shape("p", "pen", 160, 290, 140, 60, points=((0, 40), (30, 0), (60, 55), (90, 5), (140, 50)), color="primary"),
    )
)


def _step(id: str, kind: ShapeType, x: float, y: float, w: float, h: float, text: str, **look: Any) -> Shape:
    return Shape(id, kind, x, y, w, h, text=text, **look)


def _link(id: str, start: str, end: str, kind: ShapeType = "arrow", **look: Any) -> Shape:
    return Shape(id, kind, start=start, end=end, **look)


# The ends of a connector are only ids: `snap_connectors` puts them on the borders.
FLOWCHART = snap_connectors(
    (
        _step("start", "ellipse", 60, 150, 80, 50, "Start", color="success", fill=True),
        _step("read", "rect", 170, 150, 110, 50, "Read the order"),
        _step("stock", "diamond", 310, 120, 120, 110, "In stock?", color="info"),
        _step("ship", "rect", 480, 150, 100, 50, "Ship it", color="success", fill=True),
        _step("wait", "rect", 315, 262, 110, 44, "Back-order", color="warning"),
        _step("done", "ellipse", 610, 150, 80, 50, "Done", color="primary", fill=True),
        _link("f1", "start", "read"),
        _link("f2", "read", "stock"),
        _link("f3", "stock", "ship", color="success"),
        _link("f4", "stock", "wait", color="warning"),
        _link("f5", "ship", "done"),
        Shape("yes", "text", 436, 155, 30, 21, text="yes"),
        Shape("no", "text", 376, 236, 24, 21, text="no"),
    )
)

MIND_MAP = snap_connectors(
    (
        _step("root", "ellipse", 295, 135, 150, 70, "Whiteboard", color="primary", fill=True),
        _step("draw", "rect", 60, 80, 110, 44, "Draw"),
        _step("link", "rect", 60, 148, 110, 44, "Connect"),
        _step("lay", "rect", 60, 216, 110, 44, "Layers"),
        _step("embed", "rect", 560, 80, 130, 44, "Embed anything"),
        _step("export", "rect", 560, 148, 130, 44, "Export"),
        _step("save", "rect", 560, 216, 130, 44, "Versions"),
        *(_link(f"m-{end}", "root", end, "line") for end in ("draw", "link", "lay", "embed", "export", "save")),
    )
)

PHONE = (
    ("screen", "frame", 110, 80, 220, 340, "Sign in"),
    ("logo", "rect", 126, 96, 188, 50, "Logo"),
    ("mail", "text", 126, 160, 100, 21, "Email"),
    ("mail-in", "rect", 126, 184, 188, 36, ""),
    ("pass", "text", 126, 232, 100, 21, "Password"),
    ("pass-in", "rect", 126, 256, 188, 36, ""),
    ("go", "rect", 126, 312, 188, 40, "Sign in"),
    ("lost", "text", 126, 372, 150, 21, "Forgot password?"),
)
PHONE_HOME = (
    ("home", "frame", 390, 80, 220, 340, "Home"),
    ("bar", "rect", 406, 96, 188, 40, "Search"),
    ("card1", "rect", 406, 148, 188, 76, "Orders today"),
    ("card2", "rect", 406, 234, 188, 76, "Revenue"),
    ("card3", "rect", 406, 320, 188, 76, "Support"),
)
WIREFRAME = tuple(
    _step(*row, color="primary" if row[0] == "go" else "default", fill=row[0] == "go") for row in (*PHONE, *PHONE_HOME)
)

_PICTURE = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="320" height="200"><defs>'
    '<linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#6366f1"/>'
    '<stop offset="1" stop-color="#ec4899"/></linearGradient></defs><rect width="320" height="200" fill="url(#g)"/>'
    '<circle cx="230" cy="70" r="34" fill="#fde68a"/><path d="M0 200L110 90l80 80 50-40 80 70z" fill="#1e1b4b"/></svg>'
)
PICTURE = "data:image/svg+xml;base64," + base64.b64encode(_PICTURE.encode()).decode()

CONTENT = (
    Shape("chart-box", "embed", 60, 70, 350, 200, embed="chart"),
    Shape("count-box", "embed", 440, 70, 230, 160, embed="counter"),
    Shape("pic", "image", 440, 245, 120, 75, src=PICTURE),
    Shape("lost", "embed", 580, 245, 110, 75, embed="missing"),
    Shape(
        "readme",
        "markdown",
        60,
        290,
        280,
        180,
        text="## Notes\n\nA **Markdown** box: double-click to edit the source.\n\n- lists\n- `code`",
    ),
    Shape("file", "file", 370, 345, 190, 48, text="report-2026.pdf"),
)
