"""The Stepper page."""

from __future__ import annotations

from ardor import Button, Column, Row, Stepper

from ...components import demo, page
from ...registry import docs
from .state import ContentState

STEPS = [("Account", "Your details"), ("Plan", "Pick one"), ("Payment", "Card or transfer"), ("Done", "Welcome")]


def stepper_basic(s):
    with Column(gap=4, width="100%"):
        yield Stepper(STEPS, current=ContentState.step)
        with Row(gap=2, justify="end"):
            yield Button(
                "Back", variant="outline", on_click=ContentState.prev_step, disabled=s.content.step in (0, len(STEPS))
            )
            step = s.content.step
            label = "Start over" if step == len(STEPS) else "Finish" if step == len(STEPS) - 1 else "Continue"
            yield Button(label, on_click=ContentState.next_step)


def stepper_plain():
    yield Stepper(["Cart", "Delivery", "Payment"], current=1)


def stepper_vertical(s):
    with Row(gap=6, align="start"):
        yield Stepper(
            STEPS, current=ContentState.step_v, orientation="vertical", error=2 if s.content.step_error else None
        )
        yield Button(
            "Remove the error" if s.content.step_error else "Mark error on Payment",
            variant="outline", size="sm", on_click=ContentState.toggle_step_error,
        )  # fmt: skip


@docs("content", "Stepper")
def stepper_page(s):
    yield page(
        "Stepper",
        "The steps of a wizard. `current` marks where the user is; the previous ones are completed.",
        demo(
            stepper_basic,
            "With navigation",
            "`steps` accepts `(title, support)`; the buttons change `current`. Finish sets it to `len(steps)`: "
            "every step done.",
            width=40,
        ),
        demo(stepper_plain, "Titles only", "A list of texts is enough.", width=40),
        demo(stepper_vertical, "Vertical with an error", '`orientation="vertical"`; `error=` marks a step.', width=40),
        props={
            "steps": "List of titles or of `(title, support)`.",
            "current": "The active step (0 is the first); `len(steps)` marks every step done. Accepts a state "
            "field: with it, clicking a step selects it.",
            "on_change": "Handler that receives the index of the clicked step; turns the steps into buttons.",
            "orientation": "`horizontal` (default) or `vertical`.",
            "error": "Index of the step with an error (or `None`).",
        },
    )
