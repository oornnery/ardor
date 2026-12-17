"""Contador: o menor app. Botões, texto que muda, um switch ligado ao campo e um toast.

uv run python examples/counter.py          # janela nativa
uv run python examples/counter.py --web    # no navegador
"""

from leve import App, Button, Column, Row, State, Switch, Text, set_theme, toast


class Counter(State):
    count: int = 0
    dark: bool = False

    def inc(self) -> None:
        self.count += 1

    def dec(self) -> None:
        self.count -= 1

    def reset(self) -> None:
        self.count = 0
        toast("Zerado", tone="success")

    def set_dark(self, dark: bool) -> None:
        self.dark = dark
        set_theme("dark" if dark else "light")


def view(s: Counter):
    with Column(align="center", justify="center", grow=True, gap=4):
        yield Text(str(s.count), size="xl", weight="bold", key="value")
        with Row(gap=2):
            yield Button(icon="minus", on_click=Counter.dec, variant="outline", tooltip="Diminuir")
            yield Button("Zerar", on_click=Counter.reset, variant="ghost")
            yield Button(icon="plus", on_click=Counter.inc, variant="primary", tooltip="Aumentar")
        yield Switch(s.dark, "Tema escuro", on_change=Counter.set_dark)


if __name__ == "__main__":
    App(Counter(), view, title="Contador", theme="light").run()
