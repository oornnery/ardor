"""A plain thread that pushes into the UI with `App.post`: the way a core with its own loop or thread feeds an app."""

from __future__ import annotations

import itertools
import threading
from collections.abc import Callable
from typing import Any

from ardor import App

TICK_S = 0.5
_app: App[Any] | None = None
_stop = threading.Event()


def bind(app: App[Any]) -> None:
    """The showcase builds its `App` once; the thread needs it to `post`."""
    global _app
    _app = app


def start(handler: Callable[..., Any]) -> None:
    """A thread that posts `handler(state, n)` twice a second, until `stop()` or the app is gone."""
    global _stop
    _stop.set()
    _stop = stopped = threading.Event()
    threading.Thread(target=_run, args=(handler, stopped), name="showcase-ticker", daemon=True).start()


def stop() -> None:
    _stop.set()


def _run(handler: Callable[..., Any], stopped: threading.Event) -> None:
    for n in itertools.count(1):
        if stopped.wait(TICK_S) or _app is None or not _app.post(handler, n, key="ticks"):
            return
