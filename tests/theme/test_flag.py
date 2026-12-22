"""`--theme light|dark|system` forces the theme of the run, in the native window and in `--web`."""

import sys
from typing import Any

import pytest

from ardor import App, State, Text


class Plain(State):
    pass


def view(s: Plain):
    yield Text("hi")


def run(monkeypatch: pytest.MonkeyPatch, *argv: str) -> tuple[App[Any], str]:
    mode: list[str] = []
    monkeypatch.setattr("ardor.transport.native.run_native", lambda a, **kw: mode.append("native") or a.state)
    monkeypatch.setattr("ardor.transport.web.run_web", lambda a, **kw: mode.append("web") or a.state)
    monkeypatch.setattr(sys, "argv", ["prog", *argv])
    app = App(Plain(), view, theme="light")
    app.run()
    return app, mode[0]


@pytest.mark.parametrize("theme", ["light", "dark", "system"])
@pytest.mark.parametrize("flags", [(), ("--web",), ("--screenshot", "a.png")])
def test_the_theme_flag_overrides_the_apps_theme_in_every_mode(monkeypatch, theme, flags):
    app, _ = run(monkeypatch, "--theme", theme, *flags)
    assert app.theme == theme


def test_without_the_flag_the_app_keeps_its_theme(monkeypatch):
    assert run(monkeypatch)[0].theme == "light"


def test_an_unknown_theme_is_refused(monkeypatch):
    with pytest.raises(SystemExit):
        run(monkeypatch, "--theme", "sepia")
