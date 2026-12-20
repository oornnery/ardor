"""t-strings become HTML escaped according to the context."""

import pytest

from ardor.html import Element, raw, render


def test_text_and_attributes_are_escaped():
    name = '<b onclick="x">'
    out = render(t'<p title="{name}">{name}</p>')
    assert "<b" not in out
    assert "&lt;b" in out
    assert 'title="&lt;b onclick=&quot;x&quot;&gt;"' in out


def test_raw_is_not_escaped():
    assert render(t"<div>{raw('<i>ok</i>')}</div>") == "<div><i>ok</i></div>"


def test_booleans_and_lists():
    on, off, items = True, False, ["a", "<b>"]
    assert render(t"<input disabled={on} hidden={off}>") == "<input disabled >"
    assert render(t"<ul>{[t'<li>{i}</li>' for i in items]}</ul>") == "<ul><li>a</li><li>&lt;b&gt;</li></ul>"


def test_event_attribute_takes_only_functions():
    handlers = {}
    out = render(t"<button onclick={print}>x</button>", handlers)
    assert 'data-on-click="h1"' in out
    assert handlers == {"h1": print}
    code = "alert(1)"
    with pytest.raises(ValueError, match="Python function"):
        render(t"<button onclick={code}>x</button>")


def test_dangerous_urls_and_script_values_are_refused():
    url = "javascript:alert(1)"
    with pytest.raises(ValueError, match="URL"):
        render(t'<a href="{url}">x</a>')
    value = "1"
    with pytest.raises(ValueError, match="script"):
        render(t"<script>let a = {value}</script>")


def test_element_blocks_script_tags():
    with pytest.raises(ValueError, match="script"):
        Element("script")


def test_quoted_and_mixed_attributes():
    url, name = "https://x.dev/?a=1&b=2", 'a"b'
    assert render(t'<a href="{url}">x</a>') == '<a href="https://x.dev/?a=1&amp;b=2">x</a>'
    assert render(t'<p title="oi {name}">') == '<p title="oi a&quot;b">'
    with pytest.raises(ValueError, match="must be just"):
        render(t'<a href="{url}/x">x</a>')
