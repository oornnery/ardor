"""The KeyCapture page."""

from __future__ import annotations

from ardor import KeyCapture, Text

from ...components import demo, page
from ...registry import docs
from .state import InputsState


def key_capture_basic(s):
    yield KeyCapture(InputsState.record_key, label="Start and stop recording", placeholder="Press the keys")
    yield Text(f"Saved as {s.inputs.record_key or 'nothing'}", muted=True, size="sm")


def key_capture_disabled(s):
    yield KeyCapture("ctrl+s", label="Save", disabled=True)


@docs("inputs", "KeyCapture")
def key_capture(s):
    yield page(
        "KeyCapture",
        "Records a keyboard shortcut, for a settings page where the user picks the keys.",
        demo(
            key_capture_basic,
            "Default",
            "Click and press the keys. Esc cancels, Backspace clears. The text is what `set_keys` accepts.",
            width=20,
        ),
        demo(key_capture_disabled, "Disabled", width=20),
        props={
            "target": 'A text field of the state, such as `"ctrl+shift+k"`.',
            "on_capture": "Receives the text instead of writing the field: check for a conflict here.",
            "label": "Label above the field.",
            "placeholder": "Text while it is empty.",
            "disabled": "Turns the field off.",
            "aria_label": "Name for screen readers when there is no `label`.",
        },
    )
