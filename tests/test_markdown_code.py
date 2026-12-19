"""Markdown e Code: escape, links seguros, destaque e a app inteira pelo Tester."""

from ardor import App, Code, Markdown, State
from ardor.components.markdown import highlight, render_markdown
from ardor.testing import Tester


def test_markdown_basic_blocks():
    out = render_markdown("# Oi\n\ntexto **forte** e *leve* com `x<y`\n\n- a\n- b\n\n1. um\n\n> cita\n\n---")
    assert "<h1>Oi</h1>" in out
    assert "<strong>forte</strong>" in out
    assert "<em>leve</em>" in out
    assert "<code>x&lt;y</code>" in out
    assert "<ul><li>a</li><li>b</li></ul>" in out
    assert "<ol><li>um</li></ol>" in out
    assert "<blockquote>cita</blockquote>" in out
    assert "<hr>" in out


def test_markdown_escapes_html():
    out = render_markdown("<script>alert(1)</script> **<b>x</b>**\n\n# <img src=x onerror=1>")
    assert "<script" not in out
    assert "<img" not in out
    assert "<b>" not in out
    assert "&lt;script&gt;" in out


def test_markdown_links_only_safe_schemes():
    ok = render_markdown("[site](https://a.com/x?a=1&b=2) [mail](mailto:a@b.c)")
    assert 'href="https://a.com/x?a=1&amp;b=2"' in ok
    assert 'rel="noopener noreferrer"' in ok
    assert "mailto:a@b.c" in ok
    for bad in ("javascript:alert(1)", "data:text/html,x", "JaVaScRiPt:1", "//evil.com"):
        out = render_markdown(f"[clique]({bad})")
        assert "<a" not in out
        assert "href" not in out
    quote = render_markdown('[x](https://a.com/"onmouseover="1)')
    assert 'onmouseover="' not in quote


def test_markdown_fence_uses_highlight_and_copy():
    out = render_markdown("```python\n# nota\nx = 'a' + 1\n```\n\ndepois")
    assert 'class="tk-c"' in out
    assert 'class="tk-s"' in out
    assert 'class="tk-n"' in out
    assert 'aria-label="Copiar código"' in out
    assert "<p>depois</p>" in out


def test_highlight_tokens_and_escape():
    out = highlight("if x < 3:  # fim\n    return 'a<b'", "py")
    assert '<span class="tk-k">if</span>' in out
    assert '<span class="tk-n">3</span>' in out
    assert "&lt;" in out
    assert "<b" not in out
    assert 'class="tk-k">true' in highlight('{"a": true}', "json")
    assert 'class="tk-c"' in highlight("echo oi # x", "bash")
    assert 'class="tk-c"' in highlight("let a = 1 // x", "js")


def test_highlight_unknown_lang_is_plain_escaped():
    assert highlight("def <x>", "rust") == "def &lt;x&gt;"
    assert highlight("def <x>") == "def &lt;x&gt;"


class Doc(State):
    text: str = "# Um"
    code: str = "x = 1"


def view(s: Doc):
    yield Markdown(s.text, key="md")
    yield Code(s.code, lang="python", key="code")


def test_nodes_update_through_app():
    t = Tester(App(Doc(), view))
    assert "<h1>Um</h1>" in t.find("md").props["html"]
    assert t.find("code").props["lang"] == "python"
