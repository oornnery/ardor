"""FlowSteps: a flow that is an ordered list of steps, with blocks that hold other steps (repeat, if and else).

The steps live in the app state. Each page change (add, remove, move, rename, undo) reaches Python as the whole tuple
of `FlowStep`, already validated; the handler writes it.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from typing import Any

from ...icons import icon_svg
from ...tree import Node
from .flow import MAX_ID, MAX_PALETTE, MAX_TEXT, _text

type Handler = Callable[..., Any]
type Shape = tuple[str, str, bool, bool]  # kind, icon and which branches: what the page cannot change

MAX_STEPS = 500
MAX_DEPTH = 20  # blocks inside blocks
BRANCHES = ("steps", "otherwise")


@dataclass(frozen=True, slots=True)
class FlowStep:
    """A step of `FlowSteps`. `id` is unique in the whole flow; `kind` is the app's own name for what the step does.

    With `steps` (a tuple, also an empty one) it is a block that holds other steps; `otherwise` adds the else branch.
    `icon` is a Lucide name (the default says whether it is a step, a block or a block with else).
    """

    id: str
    title: str
    kind: str = ""
    icon: str | None = None
    steps: tuple[FlowStep, ...] | None = None
    otherwise: tuple[FlowStep, ...] | None = None

    def __post_init__(self) -> None:
        _text(self.id, "step id", MAX_ID)
        _text(self.title, "step title", MAX_TEXT)
        _text(self.kind, "step kind", MAX_ID, empty=True)
        if self.otherwise is not None and self.steps is None:
            raise ValueError(f"step {self.id!r}: `otherwise` needs `steps`")
        for name in BRANCHES:
            if (branch := getattr(self, name)) is not None:
                object.__setattr__(self, name, tuple(branch))
        icon_svg(self._icon)  # an unknown name raises KeyError with suggestions

    @property
    def _icon(self) -> str:
        return self.icon or (
            "git-branch" if self.otherwise is not None else "repeat" if self.steps is not None else "settings"
        )

    @property
    def _shape(self) -> Shape:
        return self.kind, self._icon, self.steps is not None, self.otherwise is not None

    def to_json(self) -> dict[str, Any]:
        branches = {name: getattr(self, name) for name in BRANCHES}
        return {
            "id": self.id,
            "title": self.title,
            "kind": self.kind,
            "icon": icon_svg(self._icon),
            "icon_name": self._icon,
            **{name: None if branch is None else [s.to_json() for s in branch] for name, branch in branches.items()},
        }


def _walk(steps: Iterable[FlowStep], depth: int = 0) -> dict[str, FlowStep]:
    """Every step by id, blocks and what they hold."""
    if depth > MAX_DEPTH:
        raise ValueError(f"the flow takes at most {MAX_DEPTH} blocks inside blocks")
    out: dict[str, FlowStep] = {}
    for step in steps:
        for found in ({step.id: step}, *(_walk(b, depth + 1) for n in BRANCHES if (b := getattr(step, n)))):
            if repeated := out.keys() & found.keys():
                raise ValueError(f"step id {min(repeated)!r} is repeated; each one needs a unique id")
            out |= found
    if len(out) > MAX_STEPS:
        raise ValueError(f"the flow takes at most {MAX_STEPS} steps")
    return out


def _clean_step(raw: Any, known: dict[str, FlowStep], shapes: frozenset[Shape], depth: int) -> FlowStep:
    if not isinstance(raw, dict) or raw.keys() != {"id", "title", "kind", "icon_name", *BRANCHES}:
        raise ValueError("invalid step")
    if not all(isinstance(raw[name], str) for name in ("id", "title", "kind", "icon_name")):
        raise ValueError("invalid step")
    branches = {n: None if raw[n] is None else _clean_steps(raw[n], known, shapes, depth + 1) for n in BRANCHES}
    shape = (raw["kind"], raw["icon_name"], *(branches[n] is not None for n in BRANCHES))
    old = known.get(raw["id"])
    if shape != old._shape if old else shape not in shapes:
        raise ValueError("the page only adds a step of the palette and only changes a title")
    if old:
        return replace(old, title=raw["title"], **branches)
    return FlowStep(raw["id"], raw["title"], raw["kind"], raw["icon_name"], **branches)


def _clean_steps(
    raw: Any, known: dict[str, FlowStep], shapes: frozenset[Shape], depth: int = 0
) -> tuple[FlowStep, ...]:
    if not isinstance(raw, list) or depth > MAX_DEPTH + 1:
        raise ValueError("invalid steps")
    return tuple(_clean_step(item, known, shapes, depth) for item in raw)


class FlowSteps(Node):
    """Steps in order, with nested blocks: a script, a recipe, a test plan. For free wires, `FlowEditor`.

    `FlowSteps(s.steps, on_change=Recipe.change, palette=[FlowStep("wait", "Wait"), FlowStep("if", "If", steps=(),
    otherwise=())])`

    `on_change(state, steps)` receives the whole tuple, validated, after each change; the handler writes it. `palette`
    lists the templates of the "Add step" menu of each list (their ids do not count; the page makes new ones).
    Dragging the grip moves a step, also into and out of a block, never into itself; its keyboard is the one of
    `Sortable`. Clicking a title renames it; Delete on the grip or on the title removes the step. Ctrl+Z undoes adding,
    removing, moving and renaming, Ctrl+Shift+Z redoes; the last 50 changes are kept. If the handler refuses
    (`ValueError`) or does not write, the page goes back in ~600 ms to what Python has. Without `on_change` nothing is
    edited.
    """

    kind = "flow-steps"

    def __init__(
        self,
        steps: Iterable[FlowStep],
        *,
        on_change: Handler | None = None,
        palette: Sequence[FlowStep] = (),
        label: str | None = None,
        **props: Any,
    ) -> None:
        items = tuple(steps)
        known = _walk(items)
        if len(palette) > MAX_PALETTE:
            raise ValueError(f"the palette takes at most {MAX_PALETTE} templates")
        names = {"grip": "grip-vertical", "plus": "plus", "x": "x", "undo": "undo-2", "redo": "redo-2"}
        super().__init__(
            steps=[s.to_json() for s in items],
            palette=[s.to_json() for s in palette] or None,
            editable=True if on_change else None,
            icons={name: icon_svg(icon) for name, icon in names.items()},
            label=label,
            **props,
        )
        self._shapes = frozenset(s._shape for t in (known.values(), *(_walk([p]).values() for p in palette)) for s in t)

        def clean(data: Any) -> tuple[FlowStep, ...]:
            changed = _clean_steps(data, known, self._shapes)
            _walk(changed)
            return changed

        self.on("change", on_change, clean=clean)

    def follow(self, old: Node) -> None:
        if isinstance(old, FlowSteps):
            self._shapes |= old._shapes  # undo brings back a removed step, of a shape no longer in the flow
