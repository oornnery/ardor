"""The effects group state: what its demos change."""

from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path
from typing import Literal

from ardor import (
    Field,
    State,
    alert,
    background,
    cancel,
    choose,
    close_window,
    confirm,
    copy,
    every,
    export_page,
    focus,
    navigate,
    open_file,
    open_path,
    open_url,
    open_window,
    pick_folder,
    prompt,
    quit_app,
    reveal_path,
    save_file,
    scroll_to,
    set_keys,
    set_title,
    stop_every,
    toast,
    window,
    window_open,
)
from ardor.effects.effects import Tone

from .jobs import broken_job, crunch, slow_report

FILES = ("report.pdf", "photos.zip", "notes.txt")
FORMATS = ["PDF", "CSV", "Excel"]
JOB = "export-job"  # the task key: `cancel(JOB)` finds it
STEPS = 20
COUNTDOWN = 5


class SysState(State):
    name: Field = Field("Mary")
    window_title: Field = Field("ardor showcase")
    link: Field = Field("https://ardor.dev/docs")
    picked: str = "No file chosen."
    saved: str = "No destination chosen."
    picture: str = "No picture taken."
    folder: str = "No folder chosen."
    total: int = 1280
    note: Field = Field()
    focus_hint: str = ""
    quit_asked: int = 0

    def go(self, page: str) -> None:
        navigate(page)

    def apply_title(self) -> None:
        set_title(self.window_title.value.strip() or "ardor")
        toast("Window title changed", description=self.window_title.value)

    def do_window(self, action: Literal["maximize", "restore", "focus", "fullscreen", "on_top", "off_top"]) -> None:
        window(action)

    def hide_a_moment(self) -> None:
        window("hide")
        background(time.sleep, 2, on_done=SysState.show_back)

    def show_back(self, _result: object) -> None:
        window("show")

    def copy_link(self) -> None:
        copy(self.link.value)
        toast("Link copied", description=self.link.value)

    def focus_name(self) -> None:
        self.focus_hint = "Focus moved to the field."
        focus("fx-name")

    def jump(self, key: str) -> None:
        scroll_to(key)

    def choose_files(self) -> None:
        open_file(SysState.files_picked, types=("Images (*.png;*.jpg)", "All (*.*)"), multiple=True)

    def files_picked(self, paths: tuple[str, ...]) -> None:
        self.picked = (
            f"{len(paths)} file(s): {', '.join(p.rsplit('/', 1)[-1] for p in paths)}" if paths else "Cancelled."
        )

    def choose_destination(self) -> None:
        save_file(SysState.destination_picked, name="report.csv", types=("CSV (*.csv)",))

    def destination_picked(self, path: str) -> None:
        self.saved = f"Would save to {path}" if path else "Cancelled."

    def take_picture(self) -> None:
        save_file(SysState.picture_path, name="page.png", types=("PNG (*.png)",))

    def picture_path(self, path: str) -> None:
        if path:
            export_page(path, on_done=SysState.picture_done)

    def picture_done(self, path: str) -> None:
        self.picture = f"Saved {path}"

    def choose_folder(self) -> None:
        pick_folder(SysState.folder_picked)

    def folder_picked(self, path: str) -> None:
        self.folder = path or "Cancelled."

    def open_here(self) -> None:
        open_path(Path.home())

    def open_github(self) -> None:
        open_url("https://github.com/oornnery/ardor")

    def reveal_here(self) -> None:
        reveal_path(Path(__file__))

    def ask_quit(self) -> None:
        self.quit_asked += 1
        confirm(
            "The showcase closes now and anything unsaved is lost.",
            SysState.quit_now,
            title="Close the showcase?",
            yes="Close",
            destructive=True,
        )

    def quit_now(self) -> None:
        quit_app()

    def grow(self) -> None:
        self.total += 320


class EffectsState(State):
    # toast, confirm, prompt, choose, alert
    toasts: int = 0
    notes: tuple[str, ...] = ("Note 1", "Note 2", "Note 3")
    bound: bool = False
    pings: int = 0
    warned: int = 0
    files: tuple[str, ...] = FILES
    answer: str = "No answer yet."
    project: str = "My project"
    export_format: str = ""
    # background, cancel
    progress: int = 0
    running: bool = False
    job_status: str = "Stopped."
    report_status: str = "No report requested."
    reporting: bool = False
    # every, stop_every
    clock: str = "--:--:--"
    ticking: bool = False
    seconds: int = 0
    left: int = COUNTDOWN
    counting: bool = False
    sys: SysState = SysState()  # pages, window and system

    # ---- toast
    def show_toast(self, tone: Tone) -> None:
        self.toasts += 1
        toast(f"Notice {self.toasts}", tone=tone, description="Disappears by itself in 4 seconds.")

    def show_long_toast(self) -> None:
        toast("Backup complete", tone="success", description="This one stays on screen longer.", duration=8.0)

    def delete_note(self) -> None:
        self.notes = self.notes[:-1]
        toast("Note deleted", action=("Undo", EffectsState.undo_delete))

    def undo_delete(self) -> None:
        self.notes = (*self.notes, f"Note {len(self.notes) + 1}")

    # ---- set_keys
    def bind_key(self) -> None:
        from ...commands import app_keys  # here: the commands import the pages

        set_keys({**app_keys(), "alt+j": EffectsState.ping})
        self.bound = True

    def unbind_key(self) -> None:
        from ...commands import app_keys  # here: the commands import the pages

        set_keys(app_keys())
        self.bound = False

    def ping(self) -> None:
        self.pings += 1

    # ---- confirm
    def ask_discard(self) -> None:
        confirm(
            "Unsaved changes will be lost.",
            EffectsState.discard,
            on_no=EffectsState.keep,
            title="Discard changes?",
            yes="Discard",
            no="Keep editing",
            destructive=True,
        )

    def discard(self) -> None:
        self.answer = "Discarded."

    def keep(self) -> None:
        self.answer = "You keep editing."

    def ask_remove(self, name: str) -> None:
        confirm(f"{name} goes to the trash.", EffectsState.remove, value=name, title="Remove file?", yes="Remove")

    def remove(self, name: str) -> None:
        self.files = tuple(f for f in self.files if f != name)
        toast(f"{name} removed")

    def restore_files(self) -> None:
        self.files = FILES

    # ---- prompt
    def ask_rename(self) -> None:
        prompt("What should the project be called?", EffectsState.rename, title="Rename", initial=self.project)

    def rename(self, text: str) -> None:
        self.project = text.strip() or self.project

    def ask_rename_file(self, name: str) -> None:
        prompt(f"New name for {name}", EffectsState.renamed_file, value=name, placeholder="file.txt", ok="Rename")

    def renamed_file(self, old: str, new: str) -> None:
        self.files = tuple(new.strip() or old if f == old else f for f in self.files)

    # ---- choose
    def ask_format(self) -> None:
        choose("Which format to export?", FORMATS, EffectsState.picked_format, title="Export")

    def picked_format(self, option: str) -> None:
        self.export_format = option
        toast(f"Exporting as {option}", tone="success")

    # ---- alert
    def warn_session(self) -> None:
        self.warned += 1
        alert("Your session expires in 5 minutes. Save what you are doing.", title="Session about to end", ok="Got it")

    # ---- background
    def start_job(self) -> None:
        self.running, self.progress = True, 0
        self.job_status = "Exporting..."
        background(
            crunch,
            STEPS,
            on_progress=EffectsState.job_progress,
            on_done=EffectsState.job_done,
            on_error=EffectsState.job_failed,
            key=JOB,
        )

    def job_progress(self, percent: int) -> None:
        self.progress = percent

    def job_done(self, result: str) -> None:
        self.running = False
        self.job_status = result
        toast("Export ready", tone="success")

    def job_failed(self, error: Exception) -> None:
        self.running = False
        self.job_status = f"Failed: {error}"

    def stop_job(self) -> None:
        cancel(JOB)
        self.running = False
        self.job_status = "Cancelled: the result, if it arrives, is discarded."

    def start_broken(self) -> None:
        self.job_status = "Running the failing task..."
        background(broken_job, on_done=EffectsState.job_done, on_error=EffectsState.job_failed)

    # ---- cancel
    def ask_report(self) -> None:
        self.reporting = True
        self.report_status = "Building the report (3 s)..."
        background(slow_report, on_done=EffectsState.report_done, key="report")

    def report_done(self, result: str) -> None:
        self.reporting = False
        self.report_status = result

    def cancel_report(self) -> None:
        cancel("report")
        self.reporting = False
        self.report_status = "Cancelled before finishing."

    # ---- every
    def toggle_clock(self) -> None:
        self.ticking = not self.ticking
        if self.ticking:
            self.tick()
            every(1, EffectsState.tick)
        else:
            stop_every(EffectsState.tick)

    def tick(self) -> None:
        self.clock = datetime.now().strftime("%H:%M:%S")
        self.seconds += 1

    # ---- stop_every
    def start_countdown(self) -> None:
        self.left, self.counting = COUNTDOWN, True
        every(1, EffectsState.count_down)

    def count_down(self) -> None:
        self.left -= 1
        if self.left <= 0:
            stop_every(EffectsState.count_down)  # the timer turns itself off at zero
            self.counting = False
            toast("Time is up", tone="warning")

    def stop_countdown(self) -> None:
        stop_every(EffectsState.count_down)
        self.counting = False


INSPECTOR = "inspector"


class WindowsState(State):
    count: int = 0

    def add(self) -> None:
        self.count += 1

    def toggle(self) -> None:
        if window_open(INSPECTOR):
            close_window(INSPECTOR)
        else:
            open_window(INSPECTOR, title="Inspector", size=(360, 260), frameless=True)
