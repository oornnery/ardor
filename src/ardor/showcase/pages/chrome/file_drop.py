"""The FileDrop page."""

from __future__ import annotations

from ardor import Badge, Column, FileDrop, Text

from ...components import demo, page
from ...registry import docs
from .state import ChromeState

IMAGES = ("Images (*.png;*.jpg;*.jpeg)",)


def filedrop_basic(s):
    yield FileDrop(
        on_pick=ChromeState.photos_picked,
        types=IMAGES,
        multiple=True,
        read=True,
        description="PNG or JPG, several. Click or drop; in the browser the file is uploaded first.",
    )
    if s.chrome.photos:
        yield Column(*(Text(name, mono=True, size="sm") for name in s.chrome.photos), gap=1)


def filedrop_single(s):
    yield FileDrop(on_pick=ChromeState.report_picked, title="Upload report", icon="file-up", types=("PDF (*.pdf)",))
    if s.chrome.report:
        yield Badge(s.chrome.report, tone="outline")


@docs("chrome", "FileDrop")
def file_drop(s):
    yield page(
        "FileDrop",
        "An area to choose files. A click opens the native open dialog, or the browser's picker with `read=True`.",
        demo(
            filedrop_basic,
            "Default",
            "`on_pick` receives the tuple of paths. With `read=True` it works under `--web` too.",
            width=26,
        ),
        demo(filedrop_single, "One file", "Without `multiple`, the dialog accepts only one.", width=26),
        props={
            "on_pick": "Handler that receives the tuple of paths.",
            "title": "Title of the area.",
            "description": "Hint text below the title.",
            "icon": "Ícone Lucide.",
            "types": "Dialog filters, like `Images (*.png;*.jpg)`.",
            "multiple": "Allows choosing several files.",
            "read": "Under `--web`, upload each file to a temp folder and give `on_pick` its path, as in native mode.",
            "max_read": "With `read`, the biggest file accepted, in bytes (5 MB by default).",
            "disabled": "Turns the area off.",
        },
    )
