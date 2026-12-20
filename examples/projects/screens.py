"""The pages of the project manager: title, icon and description."""

from __future__ import annotations

SCREENS = {
    "board": ("Board", "kanban", "Drag the cards between columns."),
    "team": ("Team", "users", "Who works on the project."),
    "review": ("Review", "git-pull-request", "Change waiting for approval."),
    "files": ("Attachments", "paperclip", "Project documents."),
}
