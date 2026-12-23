"""Native scenarios for closing the window: `on_close` and `quit_app()` never leave it frozen."""

from __future__ import annotations

import sys
import time
from typing import Any

import webview

from ardor import App, Button, State, Text, Tray, keep_open, open_window, quit_app, set_title, window
from ardor.transport.native import run_native


class Shop(State):
    closes: int = 0

    def leave(self) -> None:
        self.closes += 1
        set_title("Still here")
        window("hide")
        keep_open()

    def ask(self) -> None:
        self.closes += 1
        open_window("ask", title="Leave?")
        keep_open()

    def wave(self) -> None:
        open_window("ask", title="Bye")

    def quit(self) -> None:
        quit_app()


def shop_view(s: Shop):
    yield Text(f"closes={s.closes}", key="status")
    yield Button("Quit", on_click=Shop.quit, key="quit")


def close_app() -> App[Any]:
    return App(Shop(), shop_view, on_close=Shop.leave)


def ask_app() -> App[Any]:
    return App(Shop(), shop_view, on_close=Shop.ask, windows={"ask": shop_view})


def wave_app() -> App[Any]:
    return App(Shop(), shop_view, on_close=Shop.wave, windows={"ask": shop_view})


def tray_app() -> App[Any]:
    return App(Shop(), shop_view, tray=Tray("bell"), close_to_tray=True)


def close_asks(page: Any) -> dict[str, Any]:
    """The X with an `on_close` that asks in another window: it opens, the main one answers, and its button quits."""
    page.win.destroy()
    page.until("document.querySelector('[data-key=status]').textContent === 'closes=1'")
    ask = type(page).__new__(type(page))
    deadline = time.monotonic() + 15
    while len(webview.windows) < 2 and time.monotonic() < deadline:
        time.sleep(0.05)
    ask.win = next(w for w in webview.windows if w is not page.win)
    ask.until("document.querySelector('[data-key=status]')?.textContent === 'closes=1'", timeout=15)
    return close_quit(ask)


def close_hides(page: Any) -> dict[str, Any]:
    """The X with an `on_close` that hides the window: it stays, answers, and closes only by `quit_app()`."""
    for n in (1, 2):
        page.win.destroy()  # what the X does: the GUI thread waits for `on_close`
        page.until(f"document.querySelector('[data-key=status]').textContent === 'closes={n}'")
    page.until("document.querySelector('[data-key=quit]')")
    return close_quit(page)


def close_quit(page: Any) -> dict[str, Any]:
    """`quit_app()` with an `on_close`: `keep_open()` cancels every other close, so the run ends only if it works."""
    page.js("setTimeout(() => document.querySelector('[data-key=quit]').click(), 50); 0")
    return {}


if __name__ == "__main__":  # a run that ends by itself, with an app whose X does something else
    run_native({"keep": close_app, "tray": tray_app, "wave": wave_app}[sys.argv[1]](), smoke=10, headless=True)
