"""`App(pages=...)`, `navigate`, `current_page`, `Outlet` e o `to=` dos componentes de navegação."""

import pytest

from ardor import (
    App,
    Breadcrumb,
    Column,
    CommandPalette,
    Link,
    MenuItem,
    NavItem,
    Outlet,
    Row,
    Sidebar,
    State,
    Text,
    current_page,
    navigate,
)
from ardor.testing import Tester


class Shop(State):
    visits: int = 0

    def open_orders(self) -> None:
        self.visits += 1
        navigate("orders")

    def back(self) -> None:
        navigate(-1)

    def lost(self) -> None:
        self.visits += 100
        navigate("nope")


def home(s: Shop):
    yield Text("home")


def orders(s: Shop):
    yield Text(f"orders {s.visits}")


def shell(s: Shop):
    with Row():
        with Sidebar(title="Loja"):
            yield NavItem("Início", to="home")
            yield NavItem("Pedidos", to="orders")
        with Column():
            yield Breadcrumb([("Loja", "home"), (current_page(), current_page())], to=True)
            yield Link("ir", to="orders", key="link")
            yield Outlet()
            yield CommandPalette(items=[MenuItem("Pedidos", to="orders")], key="palette")


def open_app() -> Tester:
    return Tester(App(Shop(), pages={"home": home, "orders": orders}, layout=shell))


def test_first_page_is_default_and_navigation_swaps_page_and_marks_item():
    t = open_app()
    assert t.page == "home"
    assert "home" in t.texts()
    assert [n.props["active"] for n in (t.find("Início"), t.find("Pedidos"))] == [True, False]
    t.click("Pedidos")
    assert t.page == "orders"
    assert "orders 0" in t.texts()
    assert [n.props["active"] for n in (t.find("Início"), t.find("Pedidos"))] == [False, True]
    t.close()


def test_to_works_in_link_breadcrumb_and_palette():
    t = open_app()
    t.click("link")
    assert t.page == "orders"
    t.send("Breadcrumb", "click", "home")
    assert t.page == "home"
    t.send("palette", "item:0")
    assert t.page == "orders"
    t.close()


def test_navigate_effect_and_back_with_history():
    t = open_app()
    t.navigate("orders")
    t.navigate(-1)
    assert t.page == "home"
    t.navigate(-1)  # sem histórico: fica
    assert t.page == "home"
    t.session.submit(t.session.apply_handler, Shop.open_orders).result()
    t.settle()
    assert (t.page, t.state.visits) == ("orders", 1)
    t.session.submit(t.session.apply_handler, Shop.back).result()
    t.settle()
    assert t.page == "home"
    t.close()


def test_unknown_page_is_a_clear_error_and_discards_the_draft():
    t = open_app()
    t.session.submit(t.session.apply_handler, Shop.lost).result()
    t.settle()
    assert t.state.visits == 0
    assert t.page == "home"
    assert t.toasts  # o erro foi mostrado
    with pytest.raises(ValueError, match="página desconhecida"):
        t.navigate("nope")
    t.close()


def test_pages_without_layout_and_start():
    t = Tester(App(Shop(), pages={"home": home, "orders": orders}, start="orders"))
    assert t.texts() == ["orders 0"]
    t.close()


def test_app_needs_exactly_one_of_view_or_pages_and_a_known_start():
    with pytest.raises(TypeError):
        App(Shop())
    with pytest.raises(TypeError):
        App(Shop(), home, pages={"home": home})
    with pytest.raises(ValueError, match="start"):
        App(Shop(), pages={"home": home}, start="x")


def test_current_page_works_inside_a_handler():
    class Where(State):
        seen: str = ""

        def look(self) -> None:
            self.seen = current_page()

    def blank(s: Where):
        yield Text(s.seen)

    t = Tester(App(Where(), pages={"home": blank, "orders": blank}))
    t.navigate("orders")
    t.session.submit(t.session.apply_handler, Where.look).result()
    t.settle()
    assert t.state.seen == "orders"


def test_forward_redoes_back_and_mouse_side_buttons_walk_the_history():
    t = open_app()
    t.navigate("orders")
    t.navigate(-1)
    t.navigate(1)
    assert t.page == "orders"
    t.navigate(1)  # nada a refazer: fica
    assert t.page == "orders"
    t.session.event("app", "nav", -1)  # botão de voltar do mouse
    t.settle()
    assert t.page == "home"
    t.session.event("app", "nav", 1)
    t.settle()
    assert t.page == "orders"
    t.navigate(-1)
    t.navigate("orders")  # navegar de novo esquece o que tinha sido desfeito
    t.navigate(1)
    assert t.page == "orders"
    t.close()
