"""The chrome group state: what its demos change."""

from __future__ import annotations

from pathlib import Path

from ardor import State, toast

MAX_LISTED = 5  # files kept in the upload list


class ChromeState(State):
    searches: int = 0
    shortcuts_open: bool = False
    photos: tuple[str, ...] = ()
    report: str = ""
    files: tuple[tuple[str, int], ...] = ()
    photo: tuple[tuple[str, int], ...] = ()
    last_removed: str = ""
    summary: tuple[str, ...] = ()

    def search(self) -> None:
        self.searches += 1
        toast("Custom search", description="An `on_click` instead of the palette.")

    def open_shortcuts(self) -> None:
        self.shortcuts_open = True

    def photos_picked(self, paths: tuple[str, ...]) -> None:
        self.photos = tuple(Path(p).name for p in paths)
        toast(f"{len(paths)} file(s) chosen")

    def report_picked(self, paths: tuple[str, ...]) -> None:
        self.report = Path(paths[0]).name if paths else ""

    def add(self, files: tuple[dict, ...]) -> None:
        added = tuple((f["name"], f["size"]) for f in files)
        self.files = (*self.files, *added)[-MAX_LISTED:]

    def remove(self, index: int) -> None:
        self.last_removed = self.files[index][0]
        self.files = self.files[:index] + self.files[index + 1 :]

    def summarize(self, files: tuple[dict, ...]) -> None:
        """Reads each file from its `path`: the same code in the window and in the browser."""
        self.summary = tuple(
            f"{f['name']}: {f['size']} bytes, {len(Path(f['path']).read_bytes().splitlines())} lines" for f in files
        )

    def set_photo(self, files: tuple[dict, ...]) -> None:
        self.photo = tuple((f["name"], f["size"]) for f in files)
        toast("Photo chosen", description=files[0]["name"])

    def clear_photo(self, _index: int) -> None:
        self.photo = ()
