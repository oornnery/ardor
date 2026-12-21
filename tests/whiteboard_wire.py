"""What the Whiteboard page sends on `change`: the ids in order plus the shapes that changed."""

from typing import Any

from ardor import Shape


def wire(shapes: list[Any]) -> dict[str, Any]:
    """A change that names every shape of `shapes` in full (a new shape, or one replaced as a whole)."""
    return {"order": [s.get("id") if isinstance(s, dict) else s for s in shapes], "shapes": shapes}


def delta(before: tuple[Shape, ...], after: tuple[Shape, ...]) -> dict[str, Any]:
    """The change the page would send to go from `before` to `after`: new shapes whole, the others by changed field."""
    old = {s.id: s.to_json() for s in before}
    shapes = []
    for s in after:
        now = s.to_json()
        if s.id not in old:
            shapes.append(now)
        elif changed := {k: v for k, v in now.items() if v != old[s.id][k]}:
            shapes.append({"id": s.id, **changed})
    return {"order": [s.id for s in after], "shapes": shapes}
