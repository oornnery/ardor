"""`Dice`: sample data that is always the same, with no `random` module."""

from __future__ import annotations

from collections.abc import Sequence


class Dice:
    """A simple congruential generator: the same seed gives the same numbers on every run."""

    def __init__(self, seed: int) -> None:
        self.state = seed

    def random(self) -> float:
        self.state = (self.state * 1103515245 + 12345) % 2**31
        return self.state / 2**31

    def randrange(self, stop: int) -> int:
        return int(self.random() * stop)

    def randint(self, low: int, high: int) -> int:
        return low + self.randrange(high - low + 1)

    def uniform(self, low: float, high: float) -> float:
        return low + self.random() * (high - low)

    def choice[T](self, items: Sequence[T]) -> T:
        return items[self.randrange(len(items))]
