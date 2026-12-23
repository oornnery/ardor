"""The chrome group state: what its demos change."""

from __future__ import annotations

from contextlib import suppress
from pathlib import Path

from ardor import State, dismiss_notification, notify, quit_app, release_upload, toast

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
    notices: int = 0  # system notifications asked for
    notice_clicks: int = 0  # times one was clicked
    notice_where: str = "nothing yet"  # where the last one was shown
    call: str = "No call yet."  # the notification with buttons
    paused: bool = False  # the tray example's menu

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
        for f in files:
            with suppress(ValueError):  # in the browser the copy is ours to free; in the window the file is the user's
                release_upload(f["path"])

    def set_photo(self, files: tuple[dict, ...]) -> None:
        self.photo = tuple((f["name"], f["size"]) for f in files)
        toast("Photo chosen", description=files[0]["name"])

    def clear_photo(self, _index: int) -> None:
        self.photo = ()

    def notify_me(self) -> None:
        self.notices += 1
        notify(
            f"Backup {self.notices} finished",
            "12 files saved. Click to count it.",
            icon="database-backup",
            key="showcase-backup",  # the next one replaces this one where the system allows it
            on_click=ChromeState.notice_clicked,
            on_result=ChromeState.notice_shown,
        )

    def ring(self) -> None:
        self.call = "Ana is calling..."
        notify(
            "Ana is calling",
            "Mobile",
            icon="phone",
            key="showcase-call",
            stay=True,
            actions=[("Answer", ChromeState.answer), ("Decline", ChromeState.decline)],
        )

    def answer(self) -> None:
        self.call = "Answered."

    def decline(self) -> None:
        self.call = "Declined."

    def caller_left(self) -> None:
        dismiss_notification("showcase-call")
        self.call = "The caller gave up."

    def notice_shown(self, shown: str) -> None:
        self.notice_where = shown

    def notice_clicked(self) -> None:
        self.notice_clicks += 1
        toast("Notification clicked")

    def toggle_pause(self) -> None:
        self.paused = not self.paused

    def leave(self) -> None:
        quit_app()
