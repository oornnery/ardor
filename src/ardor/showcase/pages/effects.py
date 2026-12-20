"""Effects, part 1: notices, ready-made dialogs, background work and timers.

toast, confirm, prompt, choose, alert, background, every, cancel and stop_every. Part 2 (pages, window and
system) is in `effects_sys.py`, with the `SysState` sub-state nested in `EffectsState.sys`.
"""

from __future__ import annotations

import time
from datetime import datetime

from ardor import (
    Badge,
    Button,
    Card,
    Progress,
    Row,
    State,
    Text,
    alert,
    background,
    cancel,
    choose,
    confirm,
    every,
    prompt,
    stop_every,
    toast,
)
from ardor.effects import Tone

from ..kit import demo, page
from ..registry import docs
from .effects_sys import SysState

TONES: tuple[tuple[Tone, str], ...] = (
    ("default", "Default"),
    ("success", "Success"),
    ("info", "Info"),
    ("warning", "Warning"),
    ("destructive", "Error"),
)
FILES = ("report.pdf", "photos.zip", "notes.txt")
FORMATS = ["PDF", "CSV", "Excel"]
JOB = "export-job"  # the task key: `cancel(JOB)` finds it
STEPS = 20
COUNTDOWN = 5


def crunch(steps: int):
    """Runs on a thread: each `yield` becomes progress on screen and the `return` becomes the result."""
    for i in range(1, steps + 1):
        time.sleep(0.15)
        yield i * 100 // steps
    return f"{steps} records exported"


def slow_report() -> str:
    time.sleep(3)
    return "Report ready"


def broken_job() -> str:
    time.sleep(0.5)
    raise ValueError("the report server did not respond")


class EffectsState(State):
    # toast, confirm, prompt, choose, alert
    toasts: int = 0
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
    sys: SysState = SysState()  # pages, window and system (effects_sys.py)

    # ---- toast
    def show_toast(self, tone: Tone) -> None:
        self.toasts += 1
        toast(f"Notice {self.toasts}", tone=tone, description="Disappears by itself in 4 seconds.")

    def show_long_toast(self) -> None:
        toast("Backup complete", tone="success", description="This one stays on screen longer.", duration=8.0)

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


# ---------------------------------------------------------------- toast


def toast_tones(s):
    with Row(gap=2, wrap=True, justify="center"):
        for tone, label in TONES:
            yield Button(label, variant="outline", on_click=EffectsState.show_toast, value=tone, key=tone)
    yield Text(f"{s.effects.toasts} notices shown", muted=True, size="sm")


def toast_long(s):
    yield Button("Backup", icon="database-backup", variant="outline", on_click=EffectsState.show_long_toast)


@docs("effects", "toast")
def toast_page(s):
    yield page(
        "toast",
        "A temporary notice in the corner of the window, blocking nothing. Call it from any handler.",
        demo(toast_tones, "Tones", "`tone` picks the color and the icon; `description` adds a supporting line."),
        demo(toast_long, "Longer on screen", "`duration` is in seconds (the default is 4)."),
        props={
            "text": "The main text.",
            "tone": "`default`, `success`, `warning`, `destructive` or `info`.",
            "description": "Supporting line below the text.",
            "duration": "Seconds until it disappears.",
            "App(toast_position=)": "The corner for notices, on `App`: `bottom-right` (default), `bottom-center`, "
            "`bottom-left`, `top-right`, `top-center` or `top-left`.",
        },
    )


# ---------------------------------------------------------------- confirm


def confirm_basic(s):
    yield Button("Discard changes", variant="outline", icon="trash-2", on_click=EffectsState.ask_discard)
    yield Text(s.effects.answer, muted=True, size="sm")


def confirm_value(s):
    for name in s.effects.files:
        with Row(gap=3, align="center", justify="between", key=name):
            yield Text(name, mono=True, size="sm")
            yield Button(
                icon="trash-2",
                size="sm",
                variant="ghost",
                on_click=EffectsState.ask_remove,
                value=name,
                tooltip="Remove",
            )
    if len(s.effects.files) < len(FILES):
        yield Button("Restore list", variant="outline", size="sm", on_click=EffectsState.restore_files)


@docs("effects", "confirm")
def confirm_page(s):
    yield page(
        "confirm",
        "A yes or no question. The answer calls `on_yes` (or `on_no`) like an ordinary handler.",
        demo(confirm_basic, "Default", "`on_no` is optional; `destructive` paints the button red."),
        demo(confirm_value, "One question per item", "`value=` carries the item to the handler, no lambda.", width=18),
        props={
            "message": "The question text.",
            "on_yes": "Handler called if the user accepts.",
            "value": "What the handlers receive.",
            "on_no": "Handler called if the user declines or closes.",
            "title": "Dialog title.",
            "yes": "Accept button text.",
            "no": "Decline button text.",
            "destructive": "Paints the accept button red.",
        },
    )


# ---------------------------------------------------------------- prompt


def prompt_basic(s):
    with Row(gap=3, align="center"):
        yield Badge(s.effects.project, tone="outline")
        yield Button("Rename", icon="pencil", variant="outline", on_click=EffectsState.ask_rename)


def prompt_value(s):
    for name in s.effects.files:
        with Row(gap=3, align="center", justify="between", key=name):
            yield Text(name, mono=True, size="sm")
            yield Button(
                icon="pencil",
                size="sm",
                variant="ghost",
                on_click=EffectsState.ask_rename_file,
                value=name,
                tooltip="Rename",
            )


@docs("effects", "prompt")
def prompt_page(s):
    yield page(
        "prompt",
        "Asks for text in a dialog. `Cancel` or Esc do not call the handler.",
        demo(prompt_basic, "Default", "`initial` comes prefilled; the handler receives the text."),
        demo(prompt_value, "With value", "The handler receives `(value, text)`.", width=18),
        props={
            "message": "The prompt text.",
            "on_submit": "Handler that receives the typed text.",
            "value": "If given, the handler receives `(value, text)`.",
            "title": "Dialog title.",
            "initial": "Initial text of the field.",
            "placeholder": "Placeholder of the empty field.",
            "ok": "Confirm button text.",
            "cancel": "Cancel button text.",
        },
    )


# ---------------------------------------------------------------- choose


def choose_basic(s):
    yield Button("Export", icon="download", variant="outline", on_click=EffectsState.ask_format)
    yield Text(f"Format: {s.effects.export_format or 'none'}", muted=True, size="sm")


@docs("effects", "choose")
def choose_page(s):
    yield page(
        "choose",
        "Asks for one option from a list. The handler receives the option text; Esc cancels.",
        demo(choose_basic, "Default", "Each option is a text; the handler receives the chosen one."),
        props={
            "message": "The prompt text.",
            "options": "List of texts.",
            "on_pick": "Handler that receives the chosen option.",
            "value": "If given, the handler receives `(value, option)`.",
            "title": "Dialog title.",
            "cancel": "Cancel button text.",
        },
    )


# ---------------------------------------------------------------- alert


def alert_basic(s):
    yield Button("Show notice", icon="bell", variant="outline", on_click=EffectsState.warn_session)
    yield Text(f"{s.effects.warned} notices opened", muted=True, size="sm")


@docs("effects", "alert")
def alert_page(s):
    yield page(
        "alert",
        "A notice that needs a click to close. For something that can disappear by itself, use `toast`.",
        demo(alert_basic, "Default"),
        props={"message": "The notice text.", "title": "Dialog title.", "ok": "Button text."},
    )


# ---------------------------------------------------------------- background


def background_progress(s):
    e = s.effects
    with Row(gap=2):
        yield Button("Export", icon="play", variant="primary", loading=e.running, on_click=EffectsState.start_job)
        yield Button("Cancel", variant="outline", disabled=not e.running, on_click=EffectsState.stop_job)
    yield Progress(e.progress)
    yield Text(f"{e.progress}%  ·  {e.job_status}", muted=True, size="sm")


def background_error(s):
    yield Button("Run failing task", icon="bug", variant="outline", on_click=EffectsState.start_broken)
    yield Text(s.effects.job_status, muted=True, size="sm")


@docs("effects", "background")
def background_page(s):
    yield page(
        "background",
        "Runs a function on a thread, without freezing the screen. A generator sends progress; the "
        "result comes back in a handler.",
        demo(
            background_progress,
            "With progress",
            "Each `yield` of the generator reaches `on_progress`; the `return` reaches `on_done`.",
            width=22,
        ),
        demo(
            background_error,
            "With error",
            "An exception reaches `on_error`; without it, it shows as an app error.",
            width=22,
        ),
        props={
            "fn": "The function to run on the thread (or a generator).",
            "on_done": "Handler that receives the result.",
            "on_error": "Handler that receives the exception.",
            "on_progress": "Handler that receives each `yield` value.",
            "key": "Task name, for `cancel`. Reusing the key replaces the task.",
        },
    )


# ---------------------------------------------------------------- every


def every_clock(s):
    e = s.effects
    with Row(gap=3, align="center"):
        yield Button("Stop clock" if e.ticking else "Start clock", icon="clock", on_click=EffectsState.toggle_clock)
        yield Text(e.clock, mono=True, weight="medium")
    yield Text(f"{e.seconds} ticks", muted=True, size="sm")


@docs("effects", "every")
def every_page(s):
    yield page(
        "every",
        "Calls a handler every so many seconds, until you stop it with `stop_every`.",
        demo(every_clock, "Clock", "Calling `every` again with the same handler changes the interval."),
        props={"seconds": "The interval, in seconds.", "handler": "The handler called on each tick."},
    )


# ---------------------------------------------------------------- cancel


def cancel_report(s):
    e = s.effects
    with Row(gap=2):
        yield Button("Build report", icon="file-text", loading=e.reporting, on_click=EffectsState.ask_report)
        yield Button("Cancel", variant="outline", disabled=not e.reporting, on_click=EffectsState.cancel_report)
    yield Text(e.report_status, muted=True, size="sm")


@docs("effects", "cancel")
def cancel_page(s):
    yield page(
        "cancel",
        "Cancels a `background` task. If queued, it never starts; if running, the result is discarded.",
        demo(cancel_report, "Default", "A thread does not die midway, but `on_done` no longer runs.", width=22),
        props={"key": "The key given to `background(..., key=...)`."},
    )


# ---------------------------------------------------------------- stop_every


def stop_countdown(s):
    e = s.effects
    with Row(gap=3, align="center"):
        yield Button("Start", icon="timer", loading=e.counting, on_click=EffectsState.start_countdown)
        yield Button("Stop", variant="outline", disabled=not e.counting, on_click=EffectsState.stop_countdown)
    yield Card(Text(f"{e.left} s", mono=True, size="lg", weight="semibold"), title="Countdown")


@docs("effects", "stop_every")
def stop_every_page(s):
    yield page(
        "stop_every",
        "Stops the timer of a handler. The handler can turn itself off when the count ends.",
        demo(stop_countdown, "Countdown", "At zero, `count_down` calls `stop_every` on itself.", width=20),
        props={"handler": "The handler that was passed to `every`."},
    )
