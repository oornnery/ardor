"""Native scenarios for closing the window: `on_close` and `quit_app()` never leave it frozen."""

from __future__ import annotations

from typing import Any

from ardor import App, Button, State, Text, keep_open, quit_app, set_title, window


class Shop(State):
    closes: int = 0

    def leave(self) -> None:
        self.closes += 1
        set_title("Still here")
        window("hide")
        keep_open()

    def quit(self) -> None:
        quit_app()


def shop_view(s: Shop):
    yield Text(f"closes={s.closes}", key="status")
    yield Button("Quit", on_click=Shop.quit, key="quit")


def close_app() -> App[Any]:
    return App(Shop(), shop_view, on_close=Shop.leave)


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
