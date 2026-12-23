"""The FlowSteps page."""

from __future__ import annotations

from ardor import FlowStep, FlowSteps, Text

from ...components import demo, page
from ...registry import docs
from .state import RECIPE, StepsState, outline

PALETTE = (
    FlowStep("click", "Click a button", "click", "mouse-pointer-click"),
    FlowStep("wait", "Wait 5 seconds", "wait", "clock"),
    FlowStep("repeat", "Repeat 3 times", "repeat", steps=()),
    FlowStep("if", "If the page has an error", "if", steps=(), otherwise=()),
)


def steps_basic(s):
    yield FlowSteps(s.steps.steps, on_change=StepsState.change, palette=PALETTE, label="Order script")


def steps_outline(s):
    for line in outline(s.steps.steps):
        yield Text(line, size="sm", mono=True)


def steps_readonly(s):
    yield FlowSteps(RECIPE, label="Read-only script")


@docs("flow", "FlowSteps")
def flow_steps(s):
    yield page(
        "FlowSteps",
        "A flow as an ordered list of steps, with blocks that hold other steps: a script, a recipe, a test plan. "
        "For free wires between nodes, use `FlowEditor`.",
        demo(
            steps_basic,
            "Script",
            "Drag a grip to move a step, also into and out of a block; click a title to rename it. Keyboard, on a "
            "grip: Space picks up and drops, the arrows move, Esc cancels, Delete removes. Ctrl+Z undoes adding, "
            "removing, moving and renaming; Ctrl+Shift+Z redoes.",
            width=36,
        ),
        demo(steps_outline, "In Python", "The same steps, walked from the state.", width=36),
        demo(steps_readonly, "Read only", "Without `on_change` nothing is edited.", width=36),
        props={
            "steps": "Tuple of `FlowStep(id, title, kind, icon, steps, otherwise)`. With `steps` it is a block; "
            "`otherwise` adds the else branch.",
            "on_change": "Handler `(state, steps)`: the whole tuple, validated; write it.",
            "palette": 'Templates of the "Add step" menu: `FlowStep`s whose ids do not count.',
            "label": "Name for screen readers.",
        },
        also=("FlowStep",),
    )
