"""Props novas do acabamento da lib: Appearance(labels), Resizable(stack_below), SidePanel, Switch(aria_label),
Code(tokens)."""

import pytest

from ardor import App, Appearance, Code, Look, Resizable, Row, SidePanel, State, Switch, Tabs, Text
from ardor.testing import Tester


class S(State):
    look: Look = Look()
    width: int = 240
    on: bool = False
    tab: str = "a"


def view(s: S):
    yield Appearance(S.look, labels={"title": "Appearance", "light": "Light"}, key="look")
    yield Appearance(S.look, key="look-pt")
    yield Resizable(Text("a"), Text("b"), stack_below="40rem", key="split")
    yield Resizable(Text("a"), Text("b"), stack_below=640, key="split-px")
    with Row(key="row"):
        yield SidePanel(Text("menu"), size=S.width, minimum=100, maximum=300, key="side")
    yield Switch(S.on, aria_label="Som", key="sw")
    yield Switch(S.on, "Som", key="sw-label")
    yield Tabs(Text("x"), value=S.tab, tabs=[("a", "A")], key="tabs")
    yield Code(tokens=[("SELECT", "keyword"), (" <b>", "name"), ("1", "number")], key="code")


def make() -> Tester:
    return Tester(App(S(), view))


def test_appearance_labels_merge_with_portuguese_defaults():
    t = make()
    labels = t.find("look").props["labels"]
    assert labels["title"] == "Appearance"
    assert labels["mode"] == "Modo"
    assert t.find("look").props["modes"][0][1] == "Light"
    assert t.find("look").props["modes"][1][1] == "Escuro"
    assert t.find("look-pt").props["labels"]["title"] == "Aparência"


def test_appearance_labels_are_validated():
    with pytest.raises(ValueError, match="labels"):
        Appearance(labels={"titulo": "x"})
    with pytest.raises(ValueError, match="labels"):
        Appearance(labels={"title": 3})  # ty: ignore[invalid-argument-type]
    with pytest.raises(ValueError, match="labels"):
        Appearance(labels=["title"])  # ty: ignore[invalid-argument-type]


def test_resizable_stack_below_is_normalized_and_validated():
    t = make()
    assert t.find("split").props["stack_below"] == "40rem"
    assert t.find("split-px").props["stack_below"] == "640px"
    assert "stack_below" not in Resizable(Text("a"), Text("b")).props
    for bad in (0, -5, "grande", "40", True):
        with pytest.raises(ValueError, match="stack_below"):
            Resizable(Text("a"), Text("b"), stack_below=bad)


def test_sidepanel_writes_width_and_clamps():
    t = make()
    assert t.find("side").props["size"] == 240
    t.send("side", "change", 180)
    assert t.state.width == 180
    assert t.find("side").props["size"] == 180
    t.send("side", "change", 9999)
    assert t.state.width == 300
    t.send("side", "change", "largo")  # inválido: o erro vai para o log e o estado não muda
    assert t.state.width == 300


def test_sidepanel_validates_arguments():
    assert SidePanel(Text("a")).props["side"] == "left"
    with pytest.raises(ValueError, match="side"):
        SidePanel(side="top")  # ty: ignore[invalid-argument-type]
    with pytest.raises(ValueError, match="minimum"):
        SidePanel(minimum=500, maximum=200)
    assert SidePanel(size=9999, maximum=400).props["size"] == 400.0


def test_switch_aria_label_only_when_given():
    t = make()
    assert t.find("sw").props["aria_label"] == "Som"
    assert "aria_label" not in t.find("sw-label").props
    with pytest.raises(ValueError, match="aria_label"):
        Switch(False, aria_label=" ")


def test_code_tokens_are_escaped_and_classed():
    t = make()
    html = t.find("code").props["html"]
    assert '<span class="tk-k">SELECT</span> &lt;b&gt;<span class="tk-n">1</span>' in html
    assert t.find("code").props["text"] == "SELECT <b>1"


def test_code_tokens_reject_unknown_class_and_text():
    with pytest.raises(ValueError, match="classe"):
        Code(tokens=[("x", "rosa")])
    with pytest.raises(ValueError, match="text ou tokens"):
        Code("x", tokens=[("x", "name")])
    with pytest.raises(ValueError, match="tokens"):
        Code(tokens=["x"])  # ty: ignore[invalid-argument-type]
