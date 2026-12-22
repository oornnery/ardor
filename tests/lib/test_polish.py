"""New polish props of the lib: Appearance(labels), Resizable(stack_below), SidePanel, Switch(aria_label),
Code(tokens)."""

import pytest

from ardor import App, Appearance, Checkbox, Code, Look, Resizable, Row, SidePanel, State, Switch, Tabs, Text
from ardor.testing import Tester


class S(State):
    look: Look = Look()
    width: int = 240
    on: bool = False
    tab: str = "a"


def view(s: S):
    yield Appearance(S.look, labels={"title": "Look", "light": "Bright"}, key="look")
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


def test_appearance_labels_merge_with_defaults():
    t = make()
    labels = t.find("look").props["labels"]
    assert labels["title"] == "Look"
    assert labels["mode"] == "Mode"
    assert t.find("look").props["modes"][0][1] == "Bright"
    assert t.find("look").props["modes"][1][1] == "Dark"
    assert t.find("look-pt").props["labels"]["title"] == "Appearance"


@pytest.mark.parametrize("bad", [{"titulo": "x"}, {"title": 3}, ["title"]])
def test_appearance_labels_are_validated(bad):
    with pytest.raises(ValueError, match="labels"):
        Appearance(labels=bad)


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
    t.send("side", "change", "largo")  # invalid: the error goes to the log and the state does not change
    assert t.state.width == 300


@pytest.mark.parametrize("bad_side", ["top"])
def test_sidepanel_validates_arguments(bad_side):
    assert SidePanel(Text("a")).props["side"] == "left"
    with pytest.raises(ValueError, match="side"):
        SidePanel(side=bad_side)
    with pytest.raises(ValueError, match="minimum"):
        SidePanel(minimum=500, maximum=200)
    assert SidePanel(size=9999, maximum=400).props["size"] == 400.0


def test_switch_aria_label_only_when_given():
    t = make()
    assert t.find("sw").props["aria_label"] == "Som"
    assert "aria_label" not in t.find("sw-label").props
    with pytest.raises(ValueError, match="aria_label"):
        Switch(False, aria_label=" ")


def test_checkbox_aria_label_is_validated_and_sent():
    assert Checkbox(False, aria_label="Done").props["aria_label"] == "Done"
    with pytest.raises(ValueError, match="aria_label"):
        Checkbox(False, aria_label=" ")


def test_code_tokens_are_escaped_and_classed():
    t = make()
    html = t.find("code").props["html"]
    assert '<span class="tk-k">SELECT</span> &lt;b&gt;<span class="tk-n">1</span>' in html
    assert t.find("code").props["text"] == "SELECT <b>1"


@pytest.mark.parametrize("bad_tokens", [["x"]])
def test_code_tokens_reject_unknown_class_and_text(bad_tokens):
    with pytest.raises(ValueError, match="class"):
        Code(tokens=[("x", "rosa")])
    with pytest.raises(ValueError, match="text or tokens"):
        Code("x", tokens=[("x", "name")])
    with pytest.raises(ValueError, match="tokens"):
        Code(tokens=bad_tokens)
