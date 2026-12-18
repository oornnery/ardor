"""Calendar, DatePicker, Drawer, HoverCard, Menubar, NavigationMenu e Carousel pela app inteira."""

import pytest

from ardor import (
    App,
    Button,
    Calendar,
    Carousel,
    DatePicker,
    Drawer,
    HoverCard,
    Menubar,
    MenubarMenu,
    MenuItem,
    MenuSeparator,
    NavGroup,
    NavigationMenu,
    NavLink,
    State,
    Text,
)
from ardor.testing import Tester
from ardor.tree import build


class S(State):
    day: str = "2026-12-18"
    drawer: bool = True
    slide: int = 0
    last: str = ""

    def did(self, what: str) -> None:
        self.last = what


def view(s: S):
    yield Calendar(S.day, min="2026-12-01", key="calendar")
    yield DatePicker(S.day, label="Data", placeholder="Quando?", key="date")
    yield Drawer(Text("corpo"), open=S.drawer, title="Gaveta", key="drawer")
    with HoverCard(Button("@ardor"), key="card"):
        yield Text("Lib de UI", key="card-text")
    yield Menubar(
        MenubarMenu("Arquivo", [MenuItem("Abrir", S.did, value="abrir")]),
        MenubarMenu("Editar", [MenuItem("Desfazer", S.did, value="desfazer"), MenuSeparator()]),
        key="menubar",
    )
    yield NavigationMenu(
        [
            NavGroup("Começar", [NavLink("Instalação", S.did, "instalar", "como instalar")]),
            NavLink("Docs", S.did, "docs"),
        ],
        key="nav",
    )
    with Carousel(index=S.slide, key="carousel"):
        yield Text("um")
        yield Text("dois")


def test_calendar_and_datepicker_share_the_bound_date():
    t = Tester(App(S(), view))
    assert t.find("date").props["placeholder"] == "Quando?"
    assert t.find("date").props["calendar_icon"]
    t.change("calendar", "2026-12-25")
    assert t.state.day == "2026-12-25"
    assert t.find("date").props["value"] == "2026-12-25"
    t.change("date", "2027-01-02")
    assert t.find("calendar").props["value"] == "2027-01-02"
    t.close()


def test_calendar_rejects_a_date_that_is_not_iso():
    t = Tester(App(S(), view))
    t.change("calendar", "25/12/2026")
    assert t.state.day == "2026-12-18"
    t.close()


def test_drawer_closing_writes_false_to_state():
    t = Tester(App(S(), view))
    t.change("drawer", False)
    assert t.state.drawer is False
    t.close()


def test_hovercard_with_block_fills_the_card_not_the_trigger():
    t = Tester(App(S(), view))
    card = t.find("card")
    trigger, content = card.children
    assert trigger.props["text"] == "@ardor"
    assert content.kind == "hovercard-content"
    assert [c.key for c in content.children] == ["card-text"]
    t.close()


def test_hovercard_refuses_content_twice():
    def bad(s: S):
        with HoverCard(Button("x"), Text("arg")):
            yield Text("bloco")

    with pytest.raises(TypeError, match="não os dois"):
        build(bad, S())


def test_menubar_items_reach_their_handler_with_value():
    t = Tester(App(S(), view))
    menus = t.find("menubar").props["menus"]
    assert [m["label"] for m in menus] == ["Arquivo", "Editar"]
    t.send("menubar", "item:1:0")
    assert t.state.last == "desfazer"
    t.close()


def test_navigation_menu_links_in_groups_and_alone():
    t = Tester(App(S(), view))
    t.send("nav", "link:0:0")
    assert t.state.last == "instalar"
    t.send("nav", "link:1")
    assert t.state.last == "docs"
    assert t.find("nav").props["items"][0]["links"][0]["description"] == "como instalar"
    t.close()


def test_carousel_index_binding():
    t = Tester(App(S(), view))
    assert t.find("carousel").props["index"] == 0
    t.change("carousel", 1)
    assert t.state.slide == 1
    assert t.find("carousel").props["index"] == 1
    t.close()
