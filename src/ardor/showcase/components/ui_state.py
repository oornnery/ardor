"""`DemoUi`: the state the demo blocks need, the open tab of each one and the showcase preferences."""

from __future__ import annotations

from ardor import State, current_page, navigate

from ..registry import all_slugs

MODES = ("preview", "phone", "code")


class DemoUi(State):
    default_tab: str = "preview"
    show_import: bool = True
    show_props: bool = True
    picked: tuple[str, ...] = ()  # "<demo>:<tab>" of the demos the user touched

    def set_tab(self, value: str) -> None:
        demo_id, _, mode = value.rpartition(":")
        if mode not in MODES or not demo_id:
            raise ValueError(f"invalid tab: {value!r}")
        self.picked = (*(p for p in self.picked if not p.startswith(f"{demo_id}:")), value)

    def set_default_tab(self, tab: str) -> None:
        self.default_tab = tab
        self.picked = ()

    def step(self, delta: int) -> None:
        slugs = all_slugs()
        navigate(slugs[(slugs.index(current_page()) + delta) % len(slugs)])

    def previous_page(self) -> None:
        self.step(-1)

    def next_page(self) -> None:
        self.step(1)


def mode_of(ui: DemoUi, demo_id: str) -> str:
    """The tab a demo shows: the last one picked, or the default."""
    for entry in reversed(ui.picked):
        picked_id, _, mode = entry.rpartition(":")
        if picked_id == demo_id:
            return mode
    return ui.default_tab
