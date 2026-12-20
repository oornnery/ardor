"""The background page."""

from __future__ import annotations

from ardor import Button, Progress, Row, Text

from ...components import demo, page
from ...registry import docs
from .state import EffectsState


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
