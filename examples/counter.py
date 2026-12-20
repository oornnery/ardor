"""Counter: the smallest app. Buttons, changing text, the moon that switches the theme, and a toast.

uv run python examples/counter.py          # native window
uv run python examples/counter.py --web    # in the browser
"""

from ardor import App, Button, Column, Row, State, Text, ThemeToggle, toast


class Counter(State):
    count: int = 0
    dark: bool = False

    def inc(self) -> None:
        self.count += 1

    def dec(self) -> None:
        self.count -= 1

    def reset(self) -> None:
        self.count = 0
        toast("Reset", tone="success")


def view(s: Counter):
    with Row(justify="end"):
        yield ThemeToggle(Counter.dark, key="theme")
    with Column(align="center", justify="center", grow=True, gap=4):
        yield Text(str(s.count), size="xl", weight="bold", key="value")
        with Row(gap=2):
            yield Button(icon="minus", on_click=Counter.dec, variant="outline", tooltip="Decrease")
            yield Button("Reset", on_click=Counter.reset, variant="ghost")
            yield Button(icon="plus", on_click=Counter.inc, variant="primary", tooltip="Increase")


if __name__ == "__main__":
    App(Counter(), view, title="Counter", theme="light").run()
