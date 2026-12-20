"""Regressões da auditoria de segurança (0.0.24)."""

import time

import pytest

from ardor import App, Input, State, Switch
from ardor.components._validate import _clean_choices
from ardor.components.markdown import highlight, render_markdown
from ardor.html import render
from ardor.testing import Tester
from ardor.transport.native import bridge


def test_bridge_exposes_three_plain_functions_and_no_object_to_walk():
    functions = bridge(object())  # ty: ignore[invalid-argument-type]
    assert [f.__name__ for f in functions] == ["ready", "event", "rows"]
    for function in functions:  # sem `self`: o JS não tem de onde subir até a sessão
        assert not hasattr(function, "__self__")


@pytest.mark.parametrize("text", ["# a" + " " * 5000 + "x", "# a" + "\t" * 5000 + "x", "[a](" * 20000])
def test_markdown_does_not_backtrack_on_hostile_text(text):
    start = time.perf_counter()
    render_markdown(text)
    assert time.perf_counter() - start < 1


def test_markdown_heading_still_drops_closing_hashes():
    assert "<h2>Título</h2>" in render_markdown("## Título ##")


@pytest.mark.parametrize(
    "template",
    [
        lambda evil: t"<img src=/a.png class=item-{evil}>",
        lambda evil: t"<a href = {evil}>x</a>",
        lambda evil: t"<img alt = {evil}>",
        lambda evil: t"<div {evil}>x</div>",
    ],
)
def test_html_refuses_value_inside_a_tag_outside_quotes(template):
    with pytest.raises(ValueError, match="dentro de uma tag"):
        render(template("x onerror=alert(1)"))


def test_html_still_accepts_whole_and_quoted_attribute_values():
    evil = 'x" onerror="alert(1)'
    assert render(t'<img alt={evil} class="item-{evil}">') == (
        '<img alt="x&quot; onerror=&quot;alert(1)" class="item-x&quot; onerror=&quot;alert(1)">'
    )
    assert render(t"<p>a > b {evil}</p>").startswith("<p>a > b x&quot;")


class Form(State):
    name: str = "ana"
    dark: bool = False


def view(s):
    yield Input(Form.name, key="name")
    yield Switch(Form.dark, key="dark")


def test_bound_fields_refuse_values_of_the_wrong_type():
    t = Tester(App(Form(), view))
    t.send("name", "change", {"x": [1, 2, 3]})
    t.send("dark", "change", "yes-please")
    assert (t.state.name, t.state.dark) == ("ana", False)


def test_highlight_skips_huge_unclosed_lines():
    start = time.perf_counter()
    out = highlight('"\\' * 20_000, "python")
    assert time.perf_counter() - start < 1
    assert "<span" not in out


def test_choice_list_longer_than_the_options_is_refused():
    with pytest.raises(ValueError, match="mais itens"):
        _clean_choices(["a"] * 3, ["a", "b"])
