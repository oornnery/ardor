"""Transfer: FileUpload (drop and pick files) and TransferList (two lists to move items between)."""

from __future__ import annotations

from ardor import Column, FileUpload, State, Text, TransferList, toast

from ..kit import demo, page
from ..registry import docs

MAX_LISTED = 5
IMAGE_LIMIT = 2 * 1024 * 1024
PEOPLE = [
    ("ann", "Ann Smith"),
    ("ben", "Ben Lee"),
    ("cara", "Cara Dunn"),
    ("dan", "Dan Ross"),
    ("eve", "Eve Hall"),
    ("finn", "Finn Cole"),
    ("gina", "Gina Park"),
]
PLANS = [("free", "Free"), ("pro", "Pro"), ("team", "Team"), ("corp", "Enterprise")]


class TransferState(State):
    files: tuple[tuple[str, int], ...] = ()
    photo: tuple[tuple[str, int], ...] = ()
    chosen: tuple[str, ...] = ("ann", "cara")
    plans: tuple[str, ...] = ("pro",)
    last_removed: str = ""

    def add(self, files: tuple[dict, ...]) -> None:
        added = tuple((f["name"], f["size"]) for f in files)
        self.files = (*self.files, *added)[-MAX_LISTED:]

    def remove(self, index: int) -> None:
        self.last_removed = self.files[index][0]
        self.files = self.files[:index] + self.files[index + 1 :]

    def set_photo(self, files: tuple[dict, ...]) -> None:
        self.photo = tuple((f["name"], f["size"]) for f in files)
        toast("Photo chosen", description=files[0]["name"])

    def clear_photo(self, _index: int) -> None:
        self.photo = ()

    def set_plans(self, plans: tuple[str, ...]) -> None:
        self.plans = plans


# ---------------------------------------------------------------- FileUpload


def upload_basic(s):
    with Column(gap=2):
        yield FileUpload(
            s.transfer.files,
            on_files=TransferState.add,
            on_remove=TransferState.remove,
            multiple=True,
            description="Any type; the last five stay in the list.",
        )
        if s.transfer.last_removed:
            yield Text(f"Removed: {s.transfer.last_removed}", muted=True, size="sm")


def upload_limits(s):
    yield FileUpload(
        s.transfer.photo,
        on_files=TransferState.set_photo,
        on_remove=TransferState.clear_photo,
        accept=(".png", ".jpg", "image/webp"),
        max_size=IMAGE_LIMIT,
        title="Drop the photo here",
    )


def upload_disabled(s):
    yield FileUpload((("contract.pdf", 120_000),), on_files=TransferState.add, disabled=True)


@docs("chrome", "FileUpload")
def file_upload(s):
    yield page(
        "FileUpload",
        "A dashed area to drop or pick files, with the list of the chosen ones. In native mode a dropped file "
        "arrives with its real path; on the web, only name, size and type.",
        demo(
            upload_basic,
            "Several files",
            "Drag onto the area or use the button. The × removes from the list.",
            width=28,
        ),
        demo(upload_limits, "Type and size", "`accept` and `max_size` reject the rest with a notice.", width=28),
        demo(upload_disabled, "Disabled", width=28),
        props={
            "files": "The list the state holds: names, `(name, bytes)` or the dicts from `on_files`.",
            "on_files": "Receives the tuple of `{name, size, type}` (and `path` in native mode) that passed the rules.",
            "on_remove": "Receives the index of the clicked ×; without it the list has no ×.",
            "multiple": "Accepts several files at once.",
            "accept": "Extensions or types, as in `<input>`: `.png`, `image/*`, `image/png`.",
            "max_size": "Maximum size of each file, in bytes.",
            "title": "Main text of the area.",
            "description": "Supporting text; by default it sums up `accept` and `max_size`.",
            "disabled": "Turns the area and the list off.",
        },
    )


# ---------------------------------------------------------------- TransferList


def transfer_basic(s):
    with Column(gap=2):
        yield TransferList(PEOPLE, TransferState.chosen)
        names = dict(PEOPLE)
        yield Text(
            "In the group: " + (", ".join(names[v] for v in s.transfer.chosen) or "nobody"), muted=True, size="sm"
        )


def transfer_titles(s):
    yield TransferList(
        PLANS,
        s.transfer.plans,
        on_change=TransferState.set_plans,
        titles=("Plans", "Subscribed"),
        searchable=False,
    )


def transfer_disabled(s):
    yield TransferList(PEOPLE[:4], ("ben",), disabled=True)


@docs("choice", "TransferList")
def transfer_list(s):
    yield page(
        "TransferList",
        "Two lists, the available and the chosen, to move items from one side to the other. Check, search and move.",
        demo(
            transfer_basic,
            "Default",
            "Space checks, Enter moves, arrows navigate. Move all takes what the search leaves in view.",
            width=40,
        ),
        demo(transfer_titles, "Titles and no search", "`on_change` receives the new tuple.", width=40),
        demo(transfer_disabled, "Disabled", width=40),
        props={
            "options": "List of `(value, label)`.",
            "value": "The chosen values, in the order they were added: a state field or a tuple.",
            "on_change": "Receives the new tuple (only values from `options`); replaces the automatic write.",
            "titles": "The two titles: `(available, chosen)`.",
            "searchable": "Shows the search on each side.",
            "disabled": "Turns the lists and the buttons off.",
        },
    )
