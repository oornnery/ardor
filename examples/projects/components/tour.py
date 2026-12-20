"""The guided tour of the frame: points at the sidebar and the header buttons by key."""

from __future__ import annotations

from ardor import Tour, TourStep

from ..state import Projects

STEPS = (
    TourStep("nav", "Project menu", "Switch between board, team, review and attachments.", side="right"),
    TourStep(
        "new-task", "New task", "Opens the drawer to create a task with an assignee and a due date.", side="bottom"
    ),
    TourStep("theme", "Theme", "Switches between light and dark.", side="bottom"),
    TourStep("tour-button", "Tour", "Reopens this walkthrough whenever you want.", side="bottom"),
)


def tour(_: Projects):
    yield Tour(STEPS, step=Projects.tour, key="tour")
