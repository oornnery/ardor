"""The Dialog page."""

from __future__ import annotations

from ardor import Button, Dialog, Input, Row, Text

from ...components import demo, page
from ...registry import docs
from .state import OverlayState


def dialog_basic(s):
    yield Button("View terms", variant="outline", on_click=OverlayState.open_dialog)
    with Dialog(
        open=OverlayState.dialog, title="Terms of use", description="Read before continuing. It takes a minute."
    ):
        yield Text("You agree to use ardor for lawful purposes only and to keep your access key secret.")
        with Row(justify="end", gap=2):
            yield Button("Not now", variant="ghost", on_click=OverlayState.close_dialog)
            yield Button("Accept", variant="primary", on_click=OverlayState.accept)


def dialog_danger(s):
    yield Button("Delete account", variant="destructive", icon="trash-2", on_click=OverlayState.open_danger)
    with Dialog(
        open=OverlayState.danger,
        title="Delete the account?",
        description="This action cannot be undone. The projects and keys go with it.",
    ):
        yield Row(
            Button("Cancel", variant="outline", on_click=OverlayState.close_danger),
            Button("Delete", variant="destructive", on_click=OverlayState.delete_account),
            justify="end",
            gap=2,
        )


def dialog_form(s):
    yield Row(Text("Name:", muted=True), Text(s.overlay.saved_name, weight="medium"), gap=2)
    yield Button("Edit name", icon="pencil", variant="outline", on_click=OverlayState.open_edit)
    with Dialog(open=OverlayState.edit, title="Edit name", description="Shown on your profile."):
        yield Input(s.overlay.name, label="Full name", on_submit=OverlayState.save_name)
        with Row(justify="end", gap=2):
            yield Button("Save", variant="primary", on_click=OverlayState.save_name)


def dialog_size(s):
    with Row(gap=2, wrap=True, justify="center"):
        for size in ("sm", "md", "lg", "xl", "full"):
            yield Button(size, variant="outline", on_click=OverlayState.open_big, value=size, key=size)
    with Dialog(
        open=OverlayState.big,
        size=s.overlay.big_size,
        title=f"Window {s.overlay.big_size}",
        description="The width changes with `size`.",
    ):
        yield Text("The content adjusts; with `full` the window takes almost the whole screen.")
        yield Row(Button("Close", on_click=OverlayState.close_big), justify="end")


def dialog_locked(s):
    yield Button("Accept the policy", variant="outline", on_click=OverlayState.open_locked)
    with Dialog(
        open=OverlayState.locked,
        dismissable=False,
        title="Policy updated",
        description="Clicking outside and Esc do not close it: pick a button.",
    ):
        yield Row(
            Button("I have read and accept", variant="primary", on_click=OverlayState.close_locked), justify="end"
        )


@docs("overlay", "Dialog")
def dialog(s):
    yield page(
        "Dialog",
        "A modal window over the screen. Esc, a click on the backdrop or the close button turn the `open` field off.",
        demo(dialog_basic, "Default", "`open=State.field` binds the window to a boolean; a button turns it on."),
        demo(
            dialog_danger,
            "Destructive action",
            "For a ready-made question, `confirm()` does the same without building the dialog.",
        ),
        demo(dialog_form, "With form", "The fields inside write to the state as anywhere else."),
        demo(dialog_size, "Sizes", "`size`: `sm`, `md` (default), `lg`, `xl` and `full`."),
        demo(dialog_locked, "No outside close", "`dismissable=False`: only the buttons close it."),
        props={
            "size": "Width: `sm`, `md` (default), `lg`, `xl` or `full`.",
            "dismissable": "`False` stops closing by backdrop click and Esc; only the buttons close. Default `True`.",
            "open": "A boolean state field (`State.field`): turns the window on and off.",
            "title": "Window title.",
            "description": "Supporting text below the title.",
            "on_change": "Handler called on open or close; replaces the automatic write.",
        },
    )
