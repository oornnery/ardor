"""`export_page`: the Tester records the path; `--web` and a bad name refuse. The real picture: `native_export.py`."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest

from ardor import App, Button, State, export_page
from ardor.testing import Tester
from ardor.transport.web import WebTransport


class Lab(State):
    done: str = ""

    def shot(self) -> None:
        export_page("~/ardor-lab/page.png", on_done=Lab.finished)

    def finished(self, path: str) -> None:
        self.done = path

    def bad(self) -> None:
        export_page("page.pdf")


def view(s: Lab):
    yield Button("shot", on_click=Lab.shot, key="shot")
    yield Button("bad", on_click=Lab.bad, key="bad")


def test_export_page_asks_the_window_for_a_png_and_then_runs_on_done():
    t = Tester(App(Lab(), view))
    t.click("shot")
    assert [Path(p).name for p in t.exports] == ["page.png"]
    assert t.state.done == t.exports[0]
    assert "~" not in t.exports[0]
    t.close()


def test_export_page_refuses_a_path_that_is_not_png():
    t = Tester(App(Lab(), view))
    t.click("bad")
    assert t.exports == []
    t.close()


def test_web_transport_cannot_rasterise_the_page():
    with pytest.raises(NotImplementedError, match="native-only"):
        WebTransport.export_page(cast("Any", object()), "a.png")
