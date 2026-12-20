"""Dense panel pieces: compact density, Card with icon/meta/action, status dots, ⓘ hint and PageHeader."""

from ardor import (
    App,
    Badge,
    Button,
    Card,
    CardAction,
    Input,
    PageHeader,
    Stat,
    State,
    Switch,
    Text,
)
from ardor.testing import Tester


class S(State):
    page: str = "edit"
    name: str = "api-01"
    on: bool = False

    def go(self, page: str) -> None:
        self.page = page


def view(s: S):
    yield PageHeader(
        "api-01", Button("Test"), description="HTTP", back="Servers", on_back=S.go, value="home", key="top"
    )
    with Card(title="Servers", icon="server", meta="3 of 5 online", key="card"):
        yield CardAction(Button("Logs", key="logs"))
        yield Stat("Erros", 34, size="sm", dot="destructive", key="stat")
        yield Badge("online", tone="outline", dot="success", key="badge")
        yield Badge("live", dot=True, key="plain-dot")
        yield Input(S.name, label="Name", info="Shown in the list.", key="name")
        yield Switch(S.on, "Active", description="Out of rotation when off.", key="switch")
        yield Text("10.0.0.1", mono=True, key="host")
    yield Text(s.page, key="page")


def test_page_header_back_sends_value():
    t = Tester(App(S(), view))
    t.send("top", "back")
    assert t.state.page == "home"


def test_card_header_props_and_action_child():
    t = Tester(App(S(), view))
    card = t.find("card")
    assert card.props["meta"] == "3 of 5 online"
    assert card.props["icon"].startswith("<")  # the Lucide SVG arrives ready
    assert any(child.kind == "card-action" for child in card.children)


def test_status_dots_and_small_stat():
    t = Tester(App(S(), view))
    stat = t.find("stat").props
    assert (stat["size"], stat["dot"], stat["value"]) == ("sm", "destructive", "34")
    assert t.find("badge").props["dot"] == "success"
    assert t.find("plain-dot").props["dot"] is True


def test_field_info_switch_row_and_mono_reach_the_renderer():
    t = Tester(App(S(), view))
    assert t.find("name").props["info"] == "Shown in the list."
    assert t.find("switch").props["description"].startswith("Out")
    assert t.find("host").props["mono"] is True
    t.send("switch", "change", True)
    assert t.state.on is True


def test_density_goes_to_page_config():
    assert App(S(), view, density="compact").page_config("dark")["density"] == "compact"
    assert App(S(), view).page_config("dark")["density"] == "default"
