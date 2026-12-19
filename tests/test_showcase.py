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
    assert t.page == "button"
    t.press("alt+arrowleft")
    assert t.page == "inicio"
    t.close()


def test_themes_and_shortcuts_are_floating_not_pages():
    assert "temas" not in FIXED
    assert "atalhos" not in FIXED
    t = Tester(build_app())
    t.press("ctrl+,")
    assert t.state.themes_open is True
    t.press("ctrl+/")
    assert t.state.shortcuts_open is True
    t.close()


def test_sidebar_trigger_collapses_the_sidebar():
    t = Tester(build_app())
    trigger = next(n for n in _walk(t.tree) if n.kind == "sidebar-trigger")
    t.send(trigger, "change", True)
    assert t.state.collapsed is True
    t.press("ctrl+b")
    assert t.state.collapsed is False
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


def test_effect_alert_and_component_alert_have_their_own_pages():
    assert DOCS["alert"].name == "Alert"
    assert DOCS["alert-effect"].name == "alert"


def test_sidebar_and_prev_next_follow_the_page():
    t = Tester(build_app())
    t.navigate("button")
    assert t.page == "button"
    t.press("alt+arrowright")
    assert t.page == "button-group"
    t.close()


def test_theme_stays_in_one_place_after_the_demos():
    t = Tester(build_app())
    t.navigate("set-theme")
    t.click("dark")
    assert t.state.look.mode == "dark"
    t.press("ctrl+d")
    assert t.state.look.mode == "light"
    t.navigate("theme-toggle")
    toggle = next(n for n in _walk(t.tree) if n.kind == "theme-toggle" and n.events)
    t.send(toggle, "change", "dark")
    assert t.state.look.mode == "dark"
    t.press("ctrl+d")
    assert t.state.look.mode == "light"
    t.close()


def test_button_group_demo_picks_the_span():
    t = Tester(build_app())
    t.navigate("button-group")
    t.click("month")
    assert t.state.actions.span == "month"
    assert "Período: month" in t.texts()
    t.close()


def test_checkbox_demo_enables_its_button():
    t = Tester(build_app())
    t.navigate("checkbox")
    assert t.find("Continuar").props["disabled"] is True
    t.change("Aceito os termos de uso", True)
    assert t.find("Continuar").props["disabled"] is False
    t.click("Continuar")
    assert "Termos aceitos" in t.toasts
    t.close()


def test_select_demo_shows_the_choice():
    t = Tester(build_app())
    t.navigate("select")
    t.change("País", "pt")
    assert "País: pt" in t.texts()
    t.close()


def test_pagination_demo_lists_the_page_items():
    t = Tester(build_app())
    t.navigate("pagination")
    assert "Pedido #1010" in t.texts()  # página 3, de 5 em 5
    t.change(_first(t, "pagination"), 1)
    assert "Pedido #1000" in t.texts()
    t.close()


def test_sparkline_demo_switches_the_series():
    t = Tester(build_app())
    t.navigate("sparkline")
    assert "Último valor: 15" in t.texts()
    t.change(_first(t, "togglegroup"), "visits")
    assert "Último valor: 17" in t.texts()
    t.close()


def test_card_demo_creates_a_project_with_the_typed_name():
    t = Tester(build_app())
    t.navigate("card")
    t.type("Nome", "loja")
    t.click("Criar")
    assert "Projeto criado" in t.toasts
    assert t.state.content.project.value == ""
    t.close()


def test_empty_demo_swaps_to_the_created_project():
    t = Tester(build_app())
    t.navigate("empty")
    t.click("Novo projeto")
    assert t.state.content.has_project is True
    assert "meu-projeto" in t.texts()
    t.close()


def _first(t, kind):
    return next(n for n in _walk(t.tree) if n.kind == kind and n.events)


def _walk(node):
    yield node
    for child in node.children:
        yield from _walk(child)


def test_every_page_renders_and_every_demo_opens_its_code_tab(caplog):
    t = Tester(build_app())
    seen: dict[str, str] = {}
    for slug in registry.all_slugs():
        t.navigate(slug)
        assert t.page == slug
        for node in _walk(t.tree):
            if node.kind != "tabs" or not str(node.key).startswith("tabs-"):
                continue
            demo_id = str(node.key).removeprefix("tabs-")
            assert seen.setdefault(demo_id, slug) == slug, f"demo {demo_id} em {seen[demo_id]} e {slug}"
            t.change(node.key, f"{demo_id}:code")
            assert t.find(f"code-{demo_id}").props["text"].strip()
    assert len(seen) > 250
    assert "erro na app" not in caplog.text
    t.close()
