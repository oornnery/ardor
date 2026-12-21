"""App frame: appearance, sortable list, search, shortcuts, Fab, menu groups and sidebar."""

import re

import pytest

from ardor import (
    App,
    Appearance,
    Fab,
    Look,
    MenuItem,
    MenuLabel,
    MenuSeparator,
    NavItem,
    SearchButton,
    Select,
    Shortcuts,
    Sidebar,
    SidebarFooter,
    SidebarGroup,
    SortableList,
    State,
    ThemeToggle,
)
from ardor.components.chrome import _clean_look
from ardor.components.overlay import _menu_data
from ardor.testing import Tester
from ardor.theme import ACCENTS, look_css, luminance


class S(State):
    look: Look = Look()
    order: tuple[str, ...] = ("h2", "h1")
    region: str = "sp"
    clicks: int = 0
    dark: bool = False

    def hit(self) -> None:
        self.clicks += 1


PROTOCOLS = [("h2", "HTTP/2"), ("h1", "HTTP/1.1"), ("h3", "HTTP/3")]


def view(s: S):
    with Sidebar(title="Panel", subtitle="v1", icon="activity", key="side"):
        with SidebarGroup("Plataforma", key="group"):
            yield NavItem("Home", icon="house")
        with SidebarFooter(key="foot"):
            yield NavItem("Settings", icon="settings")
    yield Appearance(S.look, key="look")
    yield SortableList(S.order, PROTOCOLS, label="Protocolos", key="order")
    yield Select(S.region, [("sp", "São Paulo", "dot:success"), ("rj", "Rio", "house")], key="region")
    yield SearchButton(key="search")
    yield SearchButton("Open", on_click=S.hit, key="search-click")
    yield Fab("plus", "New", on_click=S.hit, key="fab")
    yield Shortcuts({"General": [("ctrl+k", "Search")]}, key="keys")
    yield ThemeToggle(key="theme")
    yield ThemeToggle(S.dark, key="theme-bound")


def make() -> Tester:
    return Tester(App(S(), view))


def _ratio(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    assert la is not None
    assert lb is not None
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def _vars(css: str, selector: str) -> dict[str, str]:
    block = re.search(re.escape(selector) + r"\{([^}]*)\}", css)
    assert block
    return dict(item.split(":", 1) for item in block[1].split(";") if item)


@pytest.mark.parametrize("accent", sorted(ACCENTS))
def test_every_accent_keeps_text_readable_in_both_modes(accent):
    css = look_css(Look(accent=accent))
    for selector in (":root", ":root.dark"):
        tokens = _vars(css, selector)
        assert _ratio(tokens["--primary"], tokens["--primary-foreground"]) >= 4.5, (accent, selector)


def test_base_tints_grays_but_keeps_white_and_black_neutral():
    tokens = _vars(look_css(Look(base="slate")), ":root")
    assert tokens["--background"] == "oklch(1 0.000 257)"  # white gets no color
    assert " 257" in tokens["--muted-foreground"]
    assert " 0.000 " not in tokens["--muted-foreground"]
    assert "--primary" not in _vars(look_css(Look()), ":root")  # neutral + default changes nothing


def test_radius_scale_and_motion_go_to_css():
    css = look_css(Look(radius=0.3, scale=110, motion=False))
    assert "--radius:0.3rem" in css
    assert "--scale:1.1" in css
    assert "transition:none!important" in css
    assert "::backdrop{transition:none!important" in css  # the <dialog> backdrop and the <details> content too
    assert "::details-content{transition:none!important" in css
    assert "transition:none" not in look_css(Look())


def test_clean_look_rejects_values_outside_the_options():
    assert _clean_look({"base": "zinc", "radius": 0.5}) == Look(base="zinc", radius=0.5)
    for bad in ({"base": "rosa"}, {"radius": 0.4}, {"scale": 300}, {"mode": "night"}, {"accent": "ouro"}, "x"):
        with pytest.raises(ValueError, match="appearance"):
            _clean_look(bad)


def test_appearance_writes_the_bound_look_and_sends_the_css():
    t = make()
    t.change("look", {"mode": "dark", "base": "stone", "accent": "green", "radius": 1.0, "scale": 90, "motion": False})
    assert t.state.look == Look(mode="dark", base="stone", accent="green", radius=1.0, scale=90, motion=False)
    props = t.find("look").props
    assert props["css"] == look_css(t.state.look)
    assert props["base"] == "stone"
    t.change("look", {"base": "rosa"})
    assert t.state.look.base == "stone"


def test_sortable_reorders_adds_and_rejects_unknown_or_repeated():
    t = make()
    assert [o["value"] for o in t.find("order").props["options"]] == ["h2", "h1", "h3"]
    t.change("order", ["h1", "h3", "h2"])
    assert t.state.order == ("h1", "h3", "h2")
    t.change("order", ["h1", "xx"])
    assert t.state.order == ("h1", "h3", "h2")
    t.change("order", ["h1", "h1"])
    assert t.state.order in {("h1", "h3", "h2"), ("h1",)}  # a repeat does not enter twice


def test_menu_label_and_select_dot_reach_the_renderer():
    data = _menu_data([MenuLabel("Go to"), MenuItem("Home", lambda: None), MenuSeparator()])
    assert data[0] == {"i": 0, "label": "Go to"}
    options = make().find("region").props["options"]
    assert options[0]["dot"] == "success"
    assert "icon" not in options[0]
    assert options[1]["icon"].startswith("<")


def test_search_button_fab_and_shortcuts():
    t = make()
    assert t.find("search").props["shortcut"] == "ctrl+k"
    assert "click" not in t.find("search").events  # without a handler, the JS opens the palette
    t.click("search-click")
    t.click("fab")
    assert t.state.clicks == 2
    assert t.find("keys").props["groups"] == [{"title": "General", "keys": [["ctrl+k", "Search"]]}]


def test_sidebar_brand_group_and_footer():
    t = make()
    side = t.find("side").props
    assert side["subtitle"] == "v1"
    assert side["icon"].startswith("<")
    assert t.find("group").kind == "sidebar-group"
    assert t.find("group").props["label"] == "Plataforma"
    assert t.find("foot").kind == "sidebar-footer"


def test_theme_toggle_sets_the_theme_and_the_bound_field():
    t = make()
    t.change("theme", "dark")
    assert t.session.theme == "dark"
    assert t.state.dark is False  # without a field, only the theme changes
    t.change("theme-bound", "dark")
    assert t.state.dark is True
    t.change("theme-bound", "night")  # outside light/dark: ignored
    assert t.session.theme == "dark"
    assert t.state.dark is True


def test_app_icon_is_kept_as_a_full_path_and_a_missing_file_is_refused(tmp_path):
    file = tmp_path / "app.png"
    file.write_bytes(b"\x89PNG")
    assert App(State(), lambda s: [], icon=file).icon == str(file.resolve())
    assert App(State(), lambda s: []).icon is None
    with pytest.raises(ValueError, match="icon="):
        App(State(), lambda s: [], icon=tmp_path / "nope.ico")
