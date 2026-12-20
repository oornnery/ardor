"""The background jobs of the effects demos: they run on a thread, off the UI."""

from __future__ import annotations

import time


def crunch(steps: int):
    """Runs on a thread: each `yield` becomes progress on screen and the `return` becomes the result."""
    for i in range(1, steps + 1):
        time.sleep(0.15)
        yield i * 100 // steps
    return f"{steps} records exported"


def slow_report() -> str:
    time.sleep(3)
    return "Report ready"


def broken_job() -> str:
    time.sleep(0.5)
    raise ValueError("the report server did not respond")
