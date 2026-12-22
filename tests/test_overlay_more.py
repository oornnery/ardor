"""Menus with submenu, check and single choice; Tooltip with align and delay; Dialog and Sheet with size and
dismissable."""

import pytest

from ardor import (
    App,
    CommandPalette,
    Dialog,
    Drawer,
    DropdownMenu,
    Menubar,
    MenubarMenu,
    MenuCheck,
    MenuItem,
    MenuRadio,
    MenuSub,
    Sheet,
    State,
    Tooltip,
)
from ardor.testing import Tester


class Prefs(State):
    grid: bool = False
    layout: str = "list"
    picked: str = ""

    def pick(self, name: str) -> None:
        self.picked = name


def view(s: Prefs):
    yield DropdownMenu(
        "Exibir",
        key="menu",
        items=[
            MenuCheck("Grade", Prefs.grid),
            MenuRadio(Prefs.layout, [("list", "List"), ("cards", "Cards")]),
            MenuSub(
                "Compartilhar",
                [MenuItem("E-mail", Prefs.pick, "email"), MenuSub("More", [MenuItem("Slack", Prefs.pick, "slack")])],
            ),
        ],
    )
    yield Menubar(MenubarMenu("File", [MenuSub("Open", [MenuItem("Recent", Prefs.pick, "recent")])]), key="bar")


def test_menu_data_carries_checked_radio_and_sub_paths():
    items = Tester(App(Prefs(), view)).find("menu").props["items"]
    assert items[0]["mode"] == "check"
    assert items[0]["checked"] is False
    assert [(i["i"], i["checked"]) for i in items[1:3]] == [("1:0", True), ("1:1", False)]
    sub = items[3]
    assert sub["i"] == 2
    assert sub["sub"][0]["i"] == "2:0"
    assert sub["sub"][1]["sub"][0]["i"] == "2:1:0"


def test_check_writes_the_bool_and_ignores_garbage():
    t = Tester(App(Prefs(), view))
    t.send("menu", "item:0", True)
    assert t.state.grid is True
    assert t.find("menu").props["items"][0]["checked"] is True
    t.send("menu", "item:0", "yes")  # not a bool: the handler does not run
    assert t.state.grid is True


def test_radio_writes_the_option_value():
    t = Tester(App(Prefs(), view))
    t.send("menu", "item:1:1")
    assert t.state.layout == "cards"
    assert [i["checked"] for i in t.find("menu").props["items"][1:3]] == [False, True]


def test_submenu_items_fire_with_their_value():
    t = Tester(App(Prefs(), view))
    t.send("menu", "item:2:0")
    assert t.state.picked == "email"
    t.send("menu", "item:2:1:0")
    assert t.state.picked == "slack"


def test_menubar_submenu_path_includes_the_menu():
    t = Tester(App(Prefs(), view))
    assert t.find("bar").props["menus"][0]["items"][0]["sub"][0]["i"] == "0:0:0"
    t.send("bar", "item:0:0:0")
    assert t.state.picked == "recent"


def test_palette_rejects_nested_entries():
    with pytest.raises(TypeError, match="CommandPalette"):
        CommandPalette(items=[MenuSub("x", [])])


def test_tooltip_align_and_delay():
    tip = Tooltip(None, "dica", side="bottom", align="end", delay=0)
    assert (tip.props["side"], tip.props["align"], tip.props["delay"]) == ("bottom", "end", 0.0)
    assert Tooltip(None, "x").props["delay"] == 0.3
    with pytest.raises(ValueError, match="align"):
        Tooltip(None, "x", align="middle")
    with pytest.raises(ValueError, match="delay"):
        Tooltip(None, "x", delay=-1)


@pytest.mark.parametrize("cls", [Dialog, Sheet, Drawer])
def test_modal_size_and_dismissable(cls):
    assert cls().props["size"] == "md"
    assert cls().props["dismissable"] is True
    modal = cls(size="xl", dismissable=False)
    assert modal.props["size"] == "xl"
    assert modal.props["dismissable"] is False
    with pytest.raises(ValueError, match="size"):
        cls(size="huge")


def test_drawer_content_width():
    assert "content" not in Drawer().props
    assert Drawer(content="lg").props["content"] == "lg"
    with pytest.raises(ValueError, match="content"):
        Drawer(content="huge")


def test_a_disabled_menu_entry_has_no_handler_even_if_the_page_forges_the_event():
    def off(s: Prefs):
        yield DropdownMenu(
            "x",
            key="menu",
            items=[
                MenuItem("Off", Prefs.pick, "item", disabled=True),
                MenuCheck("Off", Prefs.grid, disabled=True),
                MenuSub("Off", [MenuItem("In", Prefs.pick, "sub")], disabled=True),
            ],
        )

    t = Tester(App(Prefs(), off))
    menu = t.find("menu")
    assert not [name for name in menu.events if name.startswith("item:")]
    for name in ("item:0", "item:1", "item:2:0"):
        t.session.event(menu.id, name, True)
    t.settle(0.2)
    assert (t.state.picked, t.state.grid) == ("", False)
