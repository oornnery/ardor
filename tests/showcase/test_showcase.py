"""The showcase: every page builds, the demo tabs switch and the interactive demos write the state."""

import pytest

import ardor
from ardor.showcase import registry
from ardor.showcase.app import build_app
from ardor.showcase.commands import COMMANDS, app_keys
from ardor.showcase.components import fmt_type
from ardor.testing import Tester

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
    t.type("Name", "Ann")
    assert t.state.inputs.name.value == "Ann"
    assert "Hello, Ann!" in t.texts()
    t.close()


def test_prev_next_keys_walk_the_pages():
    t = Tester(build_app())
    t.press("alt+arrowright")
    assert t.page == "button"
    t.press("alt+arrowleft")
    assert t.page == "home"
    t.close()


def test_themes_and_shortcuts_are_floating_not_pages():
    assert "themes" not in FIXED
    assert "shortcuts" not in FIXED
    t = Tester(build_app())
    t.press("ctrl+,")
    assert t.state.themes_open is True
    t.press("ctrl+/")
    assert t.state.shortcuts_open is True
    t.close()


def test_a_command_has_the_same_name_and_key_everywhere():
    t = Tester(build_app())
    menubar = next(n for n in _walk(t.tree) if n.kind == "menubar")
    palette = next(n for n in _walk(t.tree) if n.kind == "command-palette")
    shown = str(menubar.props) + str(palette.props)
    for c in COMMANDS.values():
        assert shown.count(repr(c.title)) >= 1, c.title
    assert set(app_keys()) >= {"Ctrl+B", "Ctrl+D", "Ctrl+,", "Ctrl+/", "Alt+arrowleft", "Alt+arrowright"}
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
    t.navigate("settings")
    t.change("Starting tab of each demo", "code")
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
    assert "Period: month" in t.texts()
    t.close()


def test_checkbox_demo_enables_its_button():
    t = Tester(build_app())
    t.navigate("checkbox")
    assert t.find("Continue").props["disabled"] is True
    t.change("I accept the terms of use", True)
    assert t.find("Continue").props["disabled"] is False
    t.click("Continue")
    assert "Terms accepted" in t.toasts
    t.close()


def test_select_demo_shows_the_choice():
    t = Tester(build_app())
    t.navigate("select")
    t.change("Country", "ca")
    assert "Country: ca" in t.texts()
    t.close()


def test_pagination_demo_lists_the_page_items():
    t = Tester(build_app())
    t.navigate("pagination")
    assert "Order #1010" in t.texts()  # page 3, 5 per page
    t.change(_first(t, "pagination"), 1)
    assert "Order #1000" in t.texts()
    t.close()


def test_sparkline_demo_switches_the_series():
    t = Tester(build_app())
    t.navigate("sparkline")
    assert "Last value: 15" in t.texts()
    t.change(_first(t, "togglegroup"), "visits")
    assert "Last value: 17" in t.texts()
    t.close()


def test_card_demo_creates_a_project_with_the_typed_name():
    t = Tester(build_app())
    t.navigate("card")
    t.type("Name", "shop")
    t.click("Create")
    assert "Project created" in t.toasts
    assert t.state.content.project.value == ""
    t.close()


def test_empty_demo_swaps_to_the_created_project():
    t = Tester(build_app())
    t.navigate("empty")
    t.click("New project")
    assert t.state.content.has_project is True
    assert "my-project" in t.texts()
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
            assert seen.setdefault(demo_id, slug) == slug, f"demo {demo_id} in {seen[demo_id]} and {slug}"
            t.change(node.key, f"{demo_id}:code")
            assert t.find(f"code-{demo_id}").props["text"].strip()
    assert len(seen) > 250
    assert "app error" not in caplog.text
    t.close()


def test_block_editor_demo_inserts_a_chart_in_the_same_column_and_moves_a_group_to_the_top():
    t = Tester(build_app())
    t.navigate("block-editor")
    t.send("report", "slash", ["r4", "chart"])
    made = next(b for b in t.state.blocks.report if b.id == "chart3")
    assert (made.type, made.parent, made.col) == ("view", "r3", 0)
    t.send("report", "action", ["r3", "top"])
    assert t.state.blocks.report[0].id == "r3"
    assert {c.key for c in t.find("report").children} >= {"chart1", "chart2", "chart3"}
