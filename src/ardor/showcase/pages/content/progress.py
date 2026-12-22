"""The Progress page."""

from __future__ import annotations

from ardor import Button, Column, Progress, Row, Text

from ...components import demo, page
from ...registry import docs
from .state import ContentState


def progress_basic(s):
    with Column(gap=3, width="100%"):
        yield Progress(s.content.progress)
        with Row(justify="between"):
            yield Text(f"{s.content.progress}%", size="sm", muted=True)
            with Row(gap=2):
                yield Button(icon="minus", size="sm", variant="outline", on_click=ContentState.less, tooltip="Less")
                yield Button(icon="plus", size="sm", variant="outline", on_click=ContentState.more, tooltip="More")


def progress_upload(s):
    with Column(gap=3, width="100%"):
        yield Progress(s.content.progress)
        yield Button("Upload file", icon="upload", loading=s.content.running, on_click=ContentState.run_progress)


def progress_labeled(s):
    yield Progress(s.content.progress, label="File upload", show_label=True, show_value=True)


def progress_indeterminate():
    with Column(gap=2, width="100%"):
        yield Text("Preparing the environment...", size="sm", muted=True)
        yield Progress()


@docs("content", "Progress")
def progress_page(s):
    yield page(
        "Progress",
        "A progress bar from 0 to 100. With no value, it is indeterminate.",
        demo(progress_basic, "Default", "The buttons change the value in the state.", width=26),
        demo(progress_upload, "With a task", "An `async` handler advances the value at each `await`.", width=26),
        demo(
            progress_labeled,
            "With a percentage",
            "`show_value=True` writes the value beside the bar; `show_label=True` writes `label=` above it.",
            width=26,
        ),
        demo(progress_indeterminate, "Indeterminate", "`Progress()` with no value, when the end is unknown.", width=26),
        props={
            "value": "From 0 to `max`; `None` makes the bar indeterminate.",
            "max": "The value that means 100%.",
            "label": "Bar name for screen readers.",
            "show_label": "Writes the label above the bar.",
            "show_value": "Shows the percentage beside the bar.",
        },
    )
