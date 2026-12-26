"""ButtonGroup, InputGroup, Item and Resizable through the whole app."""

import pytest

from ardor import (
    App,
    Button,
    ButtonGroup,
    Input,
    InputGroup,
    Item,
    ItemGroup,
    Kbd,
    Resizable,
    Separator,
    State,
    Text,
)
from ardor.state import Field
from ardor.testing import Tester


class S(State):
    url: Field = Field("")
    sizes: tuple[float, ...] = (30.0, 70.0)
    last: str = ""

    def did(self, what: str) -> None:
        self.last = what

    def submitted(self, text: str) -> None:
        self.last = f"enviou {text}"


def view(s: S):
    with ButtonGroup(label="Actions", key="group"):
        yield Button("Sim", on_click=S.did, value="sim")
        yield Separator()
        yield Input("", placeholder="Name")
    yield InputGroup(
        s.url,
        start="https://",
        end=[Kbd("/"), Button("Ir", on_click=S.did, value="ir")],
        on_submit=S.submitted,
        key="url",
    )
    with ItemGroup():
        yield Item(title="Ana", description="ana@x.com", icon="user", on_click=S.did, value="ana", key="ana")
        yield Item(title="Bia", actions=[Button("Open", on_click=S.did, value="open")], variant="outline", size="sm")
    yield Resizable(Text("a"), Text("b"), sizes=S.sizes, with_handle=True, key="split")
    yield Text(f"last={s.last} url={s.url.value} sizes={s.sizes}", key="out")


def test_group_button_and_addon_button_click():
    t = Tester(App(S(), view))
    t.click("Sim")
    assert t.state.last == "sim"
    t.click("Ir")
    assert t.state.last == "ir"


def test_input_group_binds_field_and_submits():
    t = Tester(App(S(), view))
    t.type("url", "ardor.dev")
    assert t.state.url.value == "ardor.dev"
    t.send("url", "submit", "ardor.dev")
    assert t.state.last == "enviou ardor.dev"
    assert [c.props["align"] for c in t.find("url").children] == ["start", "end"]
    assert "https://" in t.texts()


def test_item_click_and_parts():
    t = Tester(App(S(), view))
    t.click("ana")
    assert t.state.last == "ana"
    assert {"Ana", "ana@x.com", "Bia"} <= set(t.texts())
    assert "click" not in t.find("Bia").events  # without on_click the item is not clickable
    t.click("Open")
    assert t.state.last == "open"


def test_resizable_change_updates_state():
    t = Tester(App(S(), view))
    assert t.find("split").props["sizes"] == [30.0, 70.0]
    t.send("split", "change", [45.0, 55.0])
    assert list(t.state.sizes) == [45.0, 55.0]
    assert t.find("split").props["sizes"] == [45.0, 55.0]
    assert t.find("split").props["grip"]


def test_resizable_default_sizes_and_validation():
    assert Resizable(Text("a"), Text("b")).props.get("sizes") is None
    with pytest.raises(TypeError):
        Resizable(Text("a"))
    with pytest.raises(ValueError, match="sum to 100"):
        Resizable(Text("a"), Text("b"), sizes=[30, 30])
    with pytest.raises(ValueError, match="sizes"):
        Resizable(Text("a"), Text("b"), sizes=[30, 30, 40])
    with pytest.raises(ValueError, match="minimum"):
        Resizable(Text("a"), Text("b"), sizes=[5, 95], minimum=10)


@pytest.mark.parametrize("bad", ["diagonal"])
def test_button_group_rejects_bad_orientation(bad):
    with pytest.raises(ValueError, match="orientation"):
        ButtonGroup(orientation=bad)


def kinds(item: Item) -> list[str]:
    return [child.kind for child in item.children]


def test_item_draws_the_icon_before_its_children():
    assert kinds(Item(Text("C:\\docs"), icon="folder", actions=[Button("Open")])) == [
        "item-media",
        "text",
        "item-actions",
    ]
    assert kinds(Item(Text("a"), media=Text("m"), title="t")) == ["item-media", "text", "item-content"]
