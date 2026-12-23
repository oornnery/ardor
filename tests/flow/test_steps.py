"""FlowSteps: the model, and what Python accepts from the page."""

import pytest

from ardor import App, FlowStep, FlowSteps, State
from ardor.testing import Tester

CLICK = FlowStep("b", "Click", "click")
STEPS = (
    FlowStep("a", "Open", "open"),
    FlowStep("r", "Repeat", "repeat", steps=(CLICK,)),
    FlowStep("i", "If", "if", steps=(), otherwise=(FlowStep("c", "Log", "log"),)),
)
PALETTE = (FlowStep("x", "Wait", "wait", "clock"), FlowStep("x", "Loop", "loop", steps=()))


class Script(State):
    steps: tuple[FlowStep, ...] = STEPS

    def change(self, steps: tuple[FlowStep, ...]) -> None:
        self.steps = steps


def open_app() -> Tester:
    return Tester(
        App(Script(), lambda s: FlowSteps(s.steps, on_change=Script.change, palette=PALETTE, label="Script", key="f"))
    )


def wire(step: FlowStep, **changes):
    """A step the way the page sends it."""
    data = step.to_json()
    del data["icon"]
    for name in ("steps", "otherwise"):
        branch = getattr(step, name)
        data[name] = None if branch is None else [wire(s) for s in branch]
    return data | changes


def test_moving_into_a_block_and_renaming_reach_the_state():
    t = open_app()
    a, r, i = STEPS
    t.send("f", "change", [wire(r, steps=[wire(a), wire(CLICK, title="Press")]), wire(i)])
    assert [s.id for s in t.state.steps] == ["r", "i"]
    assert [(s.id, s.title) for s in t.state.steps[0].steps or ()] == [("a", "Open"), ("b", "Press")]


def test_a_step_of_the_palette_is_added_with_its_kind_and_icon():
    t = open_app()
    t.send("f", "change", [*map(wire, STEPS), wire(PALETTE[0], id="s1")])
    assert t.state.steps[-1] == FlowStep("s1", "Wait", "wait", "clock")


def test_undo_brings_back_a_removed_step_whose_kind_is_not_in_the_palette():
    t = open_app()
    t.send("f", "change", [wire(s) for s in STEPS[1:]])
    assert len(t.state.steps) == 2
    t.send("f", "change", [wire(s) for s in STEPS])
    assert [(s.id, s.title, s.kind) for s in t.state.steps] == [(s.id, s.title, s.kind) for s in STEPS]


@pytest.mark.parametrize(
    "data",
    [
        None,
        {},
        ["a"],
        [{"id": "a"}],
        [wire(STEPS[0]), wire(STEPS[0])],
        [wire(STEPS[0], title="")],
        [wire(STEPS[0], title="x" * 201)],
        [wire(STEPS[0], title=5)],
        [wire(STEPS[0], kind="other")],
        [wire(STEPS[0], steps=[])],  # a step does not become a block
        [wire(STEPS[1], steps=None)],
        [wire(STEPS[1], steps=[wire(STEPS[1])])],
        [wire(PALETTE[0], id="new", kind="rm")],
        [wire(PALETTE[0], id="new", icon_name="nope")],
        [wire(PALETTE[0], id="")],
        [wire(STEPS[0]) | {"extra": 1}],
    ],
)
def test_what_the_page_may_not_send_is_refused(data):
    t = open_app()
    t.send("f", "change", data)
    assert t.state.steps == STEPS


def test_a_flow_takes_twenty_blocks_inside_a_block():
    def nest(levels: int) -> FlowStep:
        step = FlowStep("last", "Last")
        for n in range(levels):
            step = FlowStep(f"b{n}", "Block", steps=(step,))
        return step

    FlowSteps([nest(20)])
    with pytest.raises(ValueError, match="at most 20"):
        FlowSteps([nest(21)])


def test_a_page_cannot_nest_without_end():
    t = open_app()
    deep = wire(PALETTE[1], id="d0")
    for n in range(1, 40):
        deep = wire(PALETTE[1], id=f"d{n}", steps=[deep])
    t.send("f", "change", [deep])
    assert t.state.steps == STEPS


def test_the_constructor_refuses_repeated_ids_and_else_without_steps():
    with pytest.raises(ValueError, match="repeated"):
        FlowSteps([FlowStep("a", "One"), FlowStep("b", "Two", steps=(FlowStep("a", "Again"),))])
    with pytest.raises(ValueError, match="otherwise"):
        FlowStep("a", "One", otherwise=())


def test_without_a_handler_nothing_is_edited():
    node = FlowSteps(STEPS)
    assert "editable" not in node.props
    assert not node.events
