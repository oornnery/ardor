"""A vitrine: todas as páginas montam, as abas das demos trocam e as demos interativas gravam o estado."""

import sys
from importlib import import_module
from pathlib import Path

import pytest

import ardor

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "examples"))

from ardor.testing import Tester

# importado pelo nome: o pacote mora em examples/, que o ty não enxerga
build_app = import_module("showcase.app").build_app
fmt_type = import_module("showcase.kit").fmt_type
registry = import_module("showcase.registry")
COVERED, DOCS, FIXED, GROUPS, INFRA = registry.COVERED, registry.DOCS, registry.FIXED, registry.GROUPS, registry.INFRA


def test_every_public_name_has_a_group():
    named = {n for g in GROUPS.values() for n in g.names} | set(COVERED) | INFRA
    assert set(ardor.__all__) <= named
    assert set(COVERED.values()) <= named


def test_every_registered_page_opens():
    t = Tester(build_app())
    for slug in [*FIXED, *DOCS]:
        t.navigate(slug)
        assert t.page == slug
        assert t.texts()
    t.close()


def test_demo_tab_switches_to_code():
    t = Tester(build_app())
    t.navigate("button")
    assert t.state.ui.picked == ()
    t.change("tabs-actions.button_basic", "actions.button_basic:code")
    code = t.find("code-actions.button_basic")
    assert "on_click=ActionsState.click" in code.props["text"]
    t.change("tabs-actions.button_basic", "actions.button_basic:preview")
    assert t.state.ui.picked == ("actions.button_basic:preview",)
    t.close()


def test_typing_in_an_input_demo_updates_state():
    t = Tester(build_app())
    t.navigate("input")
    t.type("Nome", "Ana")
    assert t.state.inputs.name.value == "Ana"
    assert "Olá, Ana!" in t.texts()
    t.close()


def test_prev_next_keys_walk_the_pages():
    t = Tester(build_app())
    t.press("alt+arrowright")
    assert t.page == "temas"
    t.press("alt+arrowleft")
    assert t.page == "inicio"
    t.close()


def test_default_tab_setting_shows_code_everywhere():
    t = Tester(build_app())
    t.navigate("ajustes")
    t.change("Aba inicial de cada demo", "code")
    t.navigate("toggle")
    assert "Toggle(" in t.find("code-actions.toggle_icons").props["text"]
    t.close()


@pytest.mark.parametrize(("annotation", "text"), [(str | None, "str | None"), (int, "int")])
def test_fmt_type(annotation, text):
    assert fmt_type(annotation) == text
