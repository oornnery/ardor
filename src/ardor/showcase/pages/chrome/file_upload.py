"""The FileUpload page."""

from __future__ import annotations

from ardor import Column, FileUpload, Text

from ...components import demo, page
from ...registry import docs
from .state import ChromeState

IMAGE_LIMIT = 2 * 1024 * 1024
READ_LIMIT = 1_000_000


def upload_basic(s):
    with Column(gap=2):
        yield FileUpload(
            s.chrome.files,
            on_files=ChromeState.add,
            on_remove=ChromeState.remove,
            multiple=True,
            description="Any type; the last five stay in the list.",
        )
        if s.chrome.last_removed:
            yield Text(f"Removed: {s.chrome.last_removed}", muted=True, size="sm")


def upload_limits(s):
    yield FileUpload(
        s.chrome.photo,
        on_files=ChromeState.set_photo,
        on_remove=ChromeState.clear_photo,
        accept=(".png", ".jpg", "image/webp"),
        max_size=IMAGE_LIMIT,
        title="Drop the photo here",
    )


def upload_read(s):
    with Column(gap=2):
        yield FileUpload(
            on_files=ChromeState.summarize,
            multiple=True,
            read=True,
            max_read=READ_LIMIT,
            title="Drop text files to read them",
        )
        for line in s.chrome.summary:
            yield Text(line, mono=True, size="sm")


def upload_disabled(s):
    yield FileUpload((("contract.pdf", 120_000),), on_files=ChromeState.add, disabled=True)


@docs("chrome", "FileUpload")
def file_upload(s):
    yield page(
        "FileUpload",
        "A dashed area to drop or pick files, with the list of the chosen ones. In native mode a dropped file "
        "arrives with its real path; on the web, only name, size and type, unless `read=True`.",
        demo(
            upload_basic,
            "Several files",
            "Drag onto the area or use the button. The × removes from the list.",
            width=28,
        ),
        demo(upload_limits, "Type and size", "`accept` and `max_size` reject the rest with a notice.", width=28),
        demo(
            upload_read,
            "Read the file",
            "`read=True`: the handler gets a real `path` in the browser too; the page uploads the file first. This one "
            "reads the file and then calls `release_upload(path)`, which deletes the copy and gives its bytes back to "
            "the session quota.",
            width=28,
        ),
        demo(upload_disabled, "Disabled", width=28),
        props={
            "files": "The list the state holds: names, `(name, bytes)` or the dicts from `on_files`.",
            "on_files": "Receives the tuple of `{name, size, type}` (and `path` in native mode) that passed the rules.",
            "on_remove": "Receives the index of the clicked ×; without it the list has no ×.",
            "multiple": "Accepts several files at once.",
            "accept": "Extensions or types, as in `<input>`: `.png`, `image/*`, `image/png`.",
            "max_size": "Maximum size of each file, in bytes.",
            "read": "Under `--web`, upload each file to a temp folder so `on_files` gets a `path` as in native mode. "
            "Clicking opens the browser's picker.",
            "max_read": "With `read`, the biggest file accepted, in bytes (5 MB by default). A session keeps at most "
            "500 MB; a file the handler is done with goes back to that quota with `release_upload(path)`, and one "
            "that `accept` or `max_size` refuses is deleted at once.",
            "title": "Main text of the area.",
            "description": "Supporting text; by default it sums up `accept` and `max_size`.",
            "disabled": "Turns the area and the list off.",
        },
    )
