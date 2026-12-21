"""The custom group state: what its demos change."""

from __future__ import annotations

from ardor import Field, State, send, toast


class CustomState(State):
    name: Field = Field('<b onclick="alert(1)">Alex</b>')
    likes: int = 0
    cpu: float = 42.0
    box_clicks: int = 0

    def like(self) -> None:
        self.likes += 1

    def more(self) -> None:
        self.cpu = min(100.0, self.cpu + 9)

    def less(self) -> None:
        self.cpu = max(0.0, self.cpu - 9)

    def gauge_to(self, value: float) -> None:
        send("load-gauge", "to", value)  # straight to the gauge's JS: cpu and the tree do not change

    def gauge_clicked(self, value: float) -> None:
        toast(f"The gauge reads {value:.0f}%")

    def box_click(self) -> None:
        self.box_clicks += 1
