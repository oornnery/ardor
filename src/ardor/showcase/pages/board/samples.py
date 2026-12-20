"""Sample data of the board pages."""

from __future__ import annotations

from ardor import KanbanCard, KanbanColumn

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
