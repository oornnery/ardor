"""Board: the Kanban with an assignee filter."""

from __future__ import annotations

from ardor import Kanban, KanbanCard, KanbanColumn, Row, Select, Spacer, Text

from ..data import ALL, LANES, TAGS
from ..state import Projects


def board_page(s: Projects):
    names = [(ALL, "Everyone")] + [(n, n) for n in s.members]
    with Row(gap=3, align="end"):
        yield Select(Projects.who, names, label="Assignee", key="who")
        yield Spacer()
        yield Text(f"{sum(s.visible(t) for t in s.tasks)} tasks", muted=True, size="sm")
    columns = [
        KanbanColumn(
            key,
            title,
            tuple(
                KanbanCard(t.id, t.title, f"{t.assignee} · {t.due:%m/%d} at {t.at:%H:%M}", t.tag, TAGS[t.tag])
                for t in s.tasks
                if t.column == key
            ),
        )
        for key, title in LANES
    ]
    hidden = {t.id for t in s.tasks if not s.visible(t)}
    yield Kanban(columns, on_move=Projects.move, filter=lambda c: c.id not in hidden, label="Task board", key="board")
