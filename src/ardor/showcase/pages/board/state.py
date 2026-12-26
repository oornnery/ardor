"""The board group state: what its demos change."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable
from dataclasses import field, replace
from datetime import date, datetime
from pathlib import Path
from typing import NamedTuple

from ardor import (
    BoardView,
    Field,
    GanttTask,
    KanbanCard,
    KanbanColumn,
    KanbanMove,
    Shape,
    SortMove,
    State,
    canvas_losses,
    canvas_to_shapes,
    export_png,
    open_file,
    save_file,
    shapes_to_canvas,
    shapes_to_pdf,
    shapes_to_svg,
    toast,
    whiteboard_goto,
)

from .samples import CONTENT, DRAWING, FLOWCHART, MIND_MAP, PLAN, SPRINT, WIREFRAME

WIDGETS = {"left": ("sales", "note"), "right": ("team",), "hidden": ()}
PHASES = {"plan": ("design", "build", "ship"), "build": ("api", "page"), "ship": ()}


class SortState(State):
    widgets: dict[str, tuple[str, ...]] = field(default_factory=lambda: dict(WIDGETS))
    phases: dict[str, tuple[str, ...]] = field(default_factory=lambda: dict(PHASES))
    note: Field = Field("Call the supplier")
    last: str = "Drag a grip, or focus it and press Space."

    def move(self, move: SortMove) -> None:
        self.widgets = move.apply(self.widgets)
        self.last = f"{move.key} went {move.place} {move.target}"

    def move_phase(self, move: SortMove) -> None:
        self.phases = move.apply(self.phases)


class BoardState(State):
    columns: tuple[KanbanColumn, ...] = SPRINT
    last: str = "Drag a card, or use Space and the arrows."
    tour: int | None = None
    sides: int | None = None
    done: bool = False
    opened: KanbanCard | None = None
    showing: bool = False

    def open(self, card: KanbanCard) -> None:
        self.opened = card
        self.showing = True

    def move(self, move: KanbanMove) -> None:
        card, column, index = move
        title = next(c.title for c in self.columns if c.id == column)
        self.columns = move.apply(self.columns)
        self.last = f"{card.title}: {title}, position {index + 1}"

    def start_tour(self) -> None:
        self.tour = 0

    def start_sides(self) -> None:
        self.sides, self.done = 0, False

    def go_sides(self, index: int) -> None:
        self.sides = index

    def end_sides(self) -> None:
        self.sides, self.done = None, True
        toast("Tour ended")


class GanttState(State):
    tasks: tuple[GanttTask, ...] = PLAN
    scale: str = "week"
    last: str = "Drag a bar or its edges. Alt+arrows move the focused bar."
    opened: str = ""

    def change(self, task_id: str, start: date, end: date) -> None:
        self.tasks = tuple(replace(t, start=start, end=end) if t.id == task_id else t for t in self.tasks)
        title = next(t.title for t in self.tasks if t.id == task_id)
        self.last = f"{title}: {start:%b %d} to {end:%b %d}"

    def open(self, task_id: str) -> None:
        self.opened = next(t.title for t in self.tasks if t.id == task_id)


VERSIONS = 6  # saved versions kept


class Version(NamedTuple):
    when: str
    shapes: tuple[Shape, ...]


class WhiteboardState(State):
    shapes: tuple[Shape, ...] = DRAWING
    flow: tuple[Shape, ...] = FLOWCHART
    mind: tuple[Shape, ...] = MIND_MAP
    screens: tuple[Shape, ...] = WIREFRAME
    content: tuple[Shape, ...] = CONTENT
    count: int = 0
    opened: str = "Double-click the file card."
    sketch: tuple[Shape, ...] = DRAWING
    export_board: tuple[Shape, ...] = DRAWING
    versions: tuple[Version, ...] = ()
    mapped: tuple[Shape, ...] = MIND_MAP
    chosen: tuple[str, ...] = ()
    zoom: float = 0.8
    editing: bool = False

    def select(self, ids: tuple[str, ...]) -> None:
        self.chosen = ids

    def look(self, view: BoardView) -> None:
        self.zoom = view.zoom

    def edit(self, editing: bool) -> None:
        self.editing = editing

    def go(self, shape_id: str) -> None:
        whiteboard_goto("wb-events", shape_id)

    def clear(self) -> None:
        self.shapes = ()

    def reset(self) -> None:
        self.shapes = DRAWING

    def bump(self) -> None:
        self.count += 1

    def open_file(self, shape: Shape) -> None:
        self.opened = f"Asked to open {shape.text}"

    def save_version(self) -> None:
        stamp = Version(datetime.now().strftime("%H:%M:%S"), self.sketch)
        self.versions = (stamp, *self.versions)[:VERSIONS]

    def restore(self, index: int) -> None:
        self.sketch = self.versions[index].shapes

    def export_svg(self) -> None:
        save_file(WhiteboardState.write_svg, name="board.svg", types=("SVG (*.svg)",))

    def export_png(self) -> None:
        export_png(self.export_board, name="board.png")  # the page draws it: works in every mode

    def export_pdf(self) -> None:
        save_file(WhiteboardState.write_pdf, name="board.pdf", types=("PDF (*.pdf)",))

    def export_canvas(self) -> None:
        save_file(WhiteboardState.write_canvas, name="board.canvas", types=("JSON Canvas (*.canvas)",))

    def import_canvas(self) -> None:
        open_file(WhiteboardState.read_canvas, types=("JSON Canvas (*.canvas;*.json)",))

    def write_svg(self, path: str) -> None:
        self.write(path, lambda: shapes_to_svg(self.export_board).encode())

    def write_pdf(self, path: str) -> None:
        self.write(path, lambda: shapes_to_pdf(self.export_board))

    def write_canvas(self, path: str) -> None:
        self.write(path, lambda: json.dumps(shapes_to_canvas(self.export_board), indent=2).encode())
        lost = Counter(s.type for s in canvas_losses(self.export_board))
        if lost:
            toast("Left out of the canvas: " + ", ".join(f"{n} {kind}" for kind, n in lost.items()), tone="warning")

    def write(self, path: str, make: Callable[[], bytes]) -> None:
        """Writes what `make` builds and says where; the reason when it cannot (the PDF needs Qt)."""
        try:
            Path(path).write_bytes(make())
        except (RuntimeError, OSError) as exc:
            toast(str(exc), tone="destructive")
        else:
            toast(f"Saved {path}", tone="success")

    def read_canvas(self, paths: tuple[str, ...]) -> None:
        try:
            self.export_board = canvas_to_shapes(json.loads(Path(paths[0]).read_text()))
        except (ValueError, OSError) as exc:  # a bad JSON is a ValueError too
            toast(f"Could not import: {exc}", tone="destructive")
        else:
            toast(f"Imported {len(self.export_board)} shape(s)", tone="success")
