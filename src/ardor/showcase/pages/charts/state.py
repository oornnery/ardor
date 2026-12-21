"""The charts group state: what its demos change."""

from __future__ import annotations

from ardor import State


class ChartsState(State):
    smooth: bool = False
    period: str | None = "6m"
    stacked: bool = True
    horizontal: bool = False
    donut: bool = True
    goal: int = 72
    metric: str | None = "orders"
    ranking: str | None = "all"
    dataset: str | None = "browsers"
