"""Regressions from the security audit (0.0.24)."""

import time

import pytest

from ardor import App, Avatar, Image, Input, State, Switch
from ardor.components._validate import _clean_choices
from ardor.components.markdown import highlight, render_markdown
from ardor.html import render
from ardor.testing import Tester
from ardor.transport import native
from ardor.transport.native import bridge


def test_bridge_exposes_three_plain_functions_and_no_object_to_walk():
    functions = bridge(Tester(App(Form(), view)).session)
    assert [f.__name__ for f in functions] == ["ready", "event", "rows"]
    for function in functions:  # no `self`: the JS has nowhere to climb up to the session
        assert not hasattr(function, "__self__")


HOSTILE_ESCAPES = [
    piece * 20_000
    for piece in ("\\", "\\*", "*\\*", "**\\**", "* \\", "[\\]", "`", "`a", "~", "** \\**", "*a\\", "**a\\*")
]


@pytest.mark.parametrize(
    "text", ["# a" + " " * 5000 + "x", "# a" + "\t" * 5000 + "x", "[a](" * 20000, *HOSTILE_ESCAPES]
)
def test_markdown_does_not_backtrack_on_hostile_text(text):
    start = time.perf_counter()
    render_markdown(text)
    assert time.perf_counter() - start < 1


def test_markdown_heading_still_drops_closing_hashes():
    assert "<h2>Title</h2>" in render_markdown("## Title ##")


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
    with pytest.raises(ValueError, match="inside a tag"):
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
    with pytest.raises(ValueError, match="more items"):
        _clean_choices(["a"] * 3, ["a", "b"])


def test_forged_drop_path_is_ignored(tmp_path, monkeypatch):
    got = []
    session = Tester(App(Form(), view)).session
    monkeypatch.setattr(session, "drop", lambda node_id, paths, window: got.append(paths))

    def event(path):
        files = [{"name": "x", "pywebviewFullPath": path}]
        return {"target": {"attributes": {"data-id": "7"}}, "dataTransfer": {"files": files}}

    on_drop = native.drop_handler(session)
    real = str(tmp_path / "real.txt")
    on_drop(event("/etc/passwd"))  # only the page said so: the system never delivered this path
    delivered = native._dnd_state["paths"]
    assert isinstance(delivered, list)
    delivered += [("real.txt", real)]
    on_drop(event(real))
    on_drop(event(real))  # each drag counts once
    assert got == [[real]]


@pytest.mark.parametrize(
    "src",
    [
        "http://127.0.0.1:8000/x.png",
        "http://localhost/x.png",
        "https://192.168.0.10/x.png",
        "http://[::1]/x.png",
        "http://169.254.169.254/latest",
        "//evil.example/x.png",
        "javascript:alert(1)",
        "data:text/html,<script>1</script>",
        "ftp://example.com/x.png",
    ],
)
def test_image_and_avatar_refuse_inside_addresses_and_odd_schemes(src):
    with pytest.raises(ValueError, match="src refused"):
        Image(src)
    with pytest.raises(ValueError, match="src refused"):
        Avatar(src=src, name="Ana")
    assert Image(src, trusted=True).props["src"] == src


@pytest.mark.parametrize(
    "src",
    [
        "https://example.com/a.png",
        "foto.png",
        "/img/a.png",
        "./a.png",
        "C:\\fotos\\a.png",
        "file:///tmp/a.png",
        "data:image/png;base64,AAAA",
        "data:image/svg+xml,%3Csvg/%3E",
    ],
)
def test_image_accepts_paths_data_and_outside_urls(src):
    assert Image(src).props["src"] == src
