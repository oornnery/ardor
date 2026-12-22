"""KeyCapture: the recorded shortcut is the text `App(keys=)` and `set_keys` accept."""

from __future__ import annotations

import pytest

from ardor import App, Field, KeyCapture, State, Text, set_keys
from ardor.testing import Tester


class Prefs(State):
    combo: Field = Field("Cmd+Shift+P")
    hits: int = 0
    seen: str = ""

    def hit(self) -> None:
        self.hits += 1

    def captured(self, text: str) -> None:
        self.seen = text
        set_keys({text: Prefs.hit} if text else {})


def view(s: Prefs):
    yield KeyCapture(s.combo, placeholder="Press keys", aria_label="Palette key", key="field")
    yield KeyCapture(on_capture=Prefs.captured, key="custom")
    yield Text(s.combo, key="shown")


def test_the_value_is_shown_in_the_form_the_page_sends():
    t = Tester(App(Prefs(), view))
    assert t.find("field").props["value"] == "shift+meta+p"
    assert t.find("field").props["aria_label"] == "Palette key"
    t.close()


def test_a_captured_combo_is_written_to_the_field_and_works_in_set_keys():
    t = Tester(App(Prefs(), view))
    t.change("custom", "ctrl+shift+k")
    assert t.state.seen == "ctrl+shift+k"
    t.press("Ctrl+Shift+K")
    assert t.state.hits == 1
    t.close()


def test_the_field_is_cleared_with_an_empty_text():
    t = Tester(App(Prefs(), view))
    t.change("field", "")
    assert t.state.combo.value == ""
    t.close()


@pytest.mark.parametrize("bad", ["ctrl", "shift+ctrl+k", "Ctrl+K", "ctrl++", "ctrl+", 5, None])
def test_a_text_that_is_not_a_normal_shortcut_is_rejected(bad):
    t = Tester(App(Prefs(), view))
    t.change("field", bad)
    assert t.state.combo.value == "Cmd+Shift+P"
    t.close()


def test_aria_label_must_have_text():
    with pytest.raises(ValueError, match="aria_label"):
        KeyCapture("", aria_label=" ")
