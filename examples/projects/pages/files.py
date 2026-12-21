"""Attachments: drop, list and remove files."""

from __future__ import annotations

from ardor import Empty, FileUpload

from ..data import MAX_FILE
from ..state import Projects


def files_page(s: Projects):
    yield FileUpload(
        s.files,
        on_files=Projects.add_files,
        on_remove=Projects.drop_file,
        multiple=True,
        accept=(".pdf", ".png", ".jpg", ".md", ".txt"),
        max_size=MAX_FILE,
        title="Drop attachments here",
        key="uploads",
    )
    if not s.files:
        yield Empty(icon="paperclip", title="No attachments", description="The project files show up here.")
