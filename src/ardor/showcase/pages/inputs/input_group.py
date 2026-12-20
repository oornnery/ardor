"""The InputGroup page."""

from __future__ import annotations

from ardor import Button, InputGroup, Kbd, Text

from ...components import demo, page
from ...registry import docs
from .state import InputsState


def group_url(s):
    yield InputGroup(s.inputs.site, start="https://", label="Site address")
    yield Text(f"https://{s.inputs.site.value}", muted=True, size="sm", truncate=True)


def group_search(s):
    yield InputGroup(s.inputs.query, icon="search", placeholder="Search...", end=Kbd("/"))


def group_copy(s):
    yield InputGroup(
        s.inputs.token,
        label="API key",
        end=Button("Copy", variant="ghost", size="sm", icon="copy", on_click=InputsState.copy_token),
    )


def group_debounce(s):
    yield InputGroup(
        s.inputs.group_typed,
        icon="search",
        placeholder="Type fast",
        debounce=500,
        on_change=InputsState.group_changed,
    )
    yield Text(f"Python received {s.inputs.group_sent} submissions.", muted=True, size="sm")


def group_disabled(s):
    yield InputGroup("ardor", icon="user", end="@ardor.dev", disabled=True)


@docs("inputs", "InputGroup")
def input_group(s):
    yield page(
        "InputGroup",
        "A field with an icon, text, button or key inside the same border. Focus highlights the whole group.",
        demo(group_url, "Prefix", "`start` takes text or a node.", width=24),
        demo(group_search, "Icon and shortcut", width=24),
        demo(group_copy, "With button", "`end` takes `Button`, `Kbd`, `Icon` or `Spinner`.", width=24),
        demo(group_debounce, "Debounce", "Same as `Input`: waits 500 ms without typing.", width=24),
        demo(group_disabled, "Disabled", width=24),
        also=("Kbd",),
        props={
            "target": "A `Field` of the state.",
            "start": "Text, node or list of nodes at the start.",
            "end": "Text, node or list of nodes at the end.",
            "icon": "Lucide icon at the start.",
            "label": "Label above the field.",
            "placeholder": "Supporting text.",
            "description": "Hint below.",
            "error": "Error message.",
            "type": "Same as `Input`.",
            "on_submit": "Handler called on Enter.",
            "debounce": "Milliseconds to wait before sending the text.",
            "disabled": "Turns the field off.",
        },
    )
