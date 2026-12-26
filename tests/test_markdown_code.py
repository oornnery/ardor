"""Markdown and Code: escaping, safe links, highlighting and the whole app through the Tester."""

import html
import re

import pytest

from ardor import App, Code, Markdown, State
from ardor.components.markdown import highlight, render_markdown
from ardor.testing import Tester


def test_markdown_basic_blocks():
    out = render_markdown("# Hi\n\ntext **strong** and *light* with `x<y`\n\n- a\n- b\n\n1. one\n\n> quote\n\n---")
    assert "<h1>Hi</h1>" in out
    assert "<strong>strong</strong>" in out
    assert "<em>light</em>" in out
    assert "<code>x&lt;y</code>" in out
    assert "<ul><li>a</li><li>b</li></ul>" in out
    assert "<ol><li>one</li></ol>" in out
    assert "<blockquote>quote</blockquote>" in out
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
        out = render_markdown(f"[click]({bad})")
        assert "<a" not in out
        assert "href" not in out
    quote = render_markdown('[x](https://a.com/"onmouseover="1)')
    assert 'onmouseover="' not in quote


def test_markdown_fence_uses_highlight_and_copy():
    out = render_markdown("```python\n# note\nx = 'a' + 1\n```\n\nafter")
    assert 'class="tk-c"' in out
    assert 'class="tk-s"' in out
    assert 'class="tk-n"' in out
    assert 'aria-label="Copy code"' in out
    assert "<p>after</p>" in out


def code_of(text):
    """The text of each code block drawn from `text`, and what is left around them."""
    out = render_markdown(text)
    return re.findall(r"<code>(.*?)</code></pre>", out, re.DOTALL), re.sub(r"<div.*?</div>", "|", out, flags=re.DOTALL)


@pytest.mark.parametrize(
    ("text", "code", "around"),
    [
        ("````\nx\n```\n# no title\n````\nafter", "x\n```\n# no title", "|<p>after</p>"),
        ("```\nx\n```py\ny\n`````", "x\n```py\ny", "|"),  # text after it: not a closing fence; a longer one is
        ("~~~\n# x\n```\n~~~~\nafter", "# x\n```", "|<p>after</p>"),
        ("- a\n  ~~~~\n  ~~~\n  ~~~~\n- b", "~~~", "<ul><li>a|</li><li>b</li></ul>"),
        ("```\nopen to the end", "open to the end", "|"),
    ],
)
def test_code_block_ends_at_a_fence_like_the_one_that_opened_it(text, code, around):
    assert code_of(text) == ([code], around)


def test_three_backticks_around_words_in_a_line_are_not_a_block():
    assert "<pre" not in render_markdown("```a``` b\n\n# c") + render_markdown("~~~ a ~~~\n\n# c")


@pytest.mark.parametrize(
    ("text", "out"),
    [
        (r"\[here\](https://example.com)", "[here](https://example.com)"),
        (r"\*a\* \`b\` \<i\> \\", "*a* `b` &lt;i&gt; \\"),
        (r"*a\*b* **c\*\*d**", "<em>a*b</em> <strong>c**d</strong>"),
        (r"C:\Users \é", r"C:\Users \é"),  # only ASCII punctuation can be escaped
        (r"`a\*b`", r"<code>a\*b</code>"),  # code is literal
        (r"[a\]b](javascript:x)", "[a]b](javascript:x)"),
    ],
)
def test_backslash_makes_punctuation_literal(text, out):
    assert render_markdown(text) == f"<p>{out}</p>"


def test_escaped_text_never_becomes_markup():
    """What an app does with text it did not write: a backslash before all the punctuation."""
    text = "# *a* **b** `c` [d](https://e.f) - > ~~~ \\ <b>"
    escaped = re.sub(r"([!-/:-@\[-`{-~])", r"\\\1", text)
    assert render_markdown(escaped) == f"<p>{html.escape(text)}</p>"


def test_escaped_link_label_and_heading():
    assert ">a]b</a>" in render_markdown(r"[a\]b](https://a.com)")
    assert render_markdown("\\# a") == "<p># a</p>"
    assert render_markdown("# C\\#") == render_markdown("# C#") == "<h1>C#</h1>"


def test_highlight_tokens_and_escape():
    out = highlight("if x < 3:  # end\n    return 'a<b'", "py")
    assert '<span class="tk-k">if</span>' in out
    assert '<span class="tk-n">3</span>' in out
    assert "&lt;" in out
    assert "<b" not in out
    assert 'class="tk-b">true' in highlight('{"a": true}', "json")
    assert 'class="tk-c"' in highlight("echo hi # x", "bash")
    assert 'class="tk-c"' in highlight("let a = 1 // x", "js")


def test_highlight_python_names_decorators_builtins_and_fstrings():
    out = highlight('@app.get("/x")\nclass Foo:\n    def bar(self):\n        return f"{n} {{x}}" or None', "python")
    assert '<span class="tk-d">@app.get</span>' in out
    assert '<span class="tk-f">Foo</span>' in out
    assert '<span class="tk-f">bar</span>' in out
    assert '<span class="tk-b">self</span>' in out
    assert '<span class="tk-b">None</span>' in out
    assert '<span class="tk-i">{n}</span>' in out
    assert "{{x}}" in out
    assert 'class="tk-i">{{' not in out
    assert 'class="tk-i"' not in highlight('"{n}"', "python")  # without the f prefix there is no interpolation


def test_highlight_markup_and_data_languages():
    assert '<span class="tk-t">&lt;a</span> <span class="tk-a">href</span>' in highlight('<a href="x">', "html")
    css = highlight(".a{color:#fff;margin:0.5rem}@media x{}", "css")
    assert '<span class="tk-a">color</span>' in css
    assert '<span class="tk-n">#fff</span>' in css
    assert '<span class="tk-k">@media</span>' in css
    toml = highlight('[tool.x]\nname = "a"  # c', "toml")
    assert '<span class="tk-t">[tool.x]</span>' in toml
    assert '<span class="tk-a">name</span>' in toml
    assert '<span class="tk-a">url</span>: http' in highlight("url: http://a", "yml")
    sql = highlight("select a from t where x = 'y'", "sql")
    assert '<span class="tk-k">select</span>' in sql
    assert '<span class="tk-s">&#x27;y&#x27;</span>' in sql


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
    assert '<h1 id="md-um">Um</h1>' in t.find("md").props["html"]
    assert t.find("code").props["lang"] == "python"


def test_markdown_fenced_code_in_a_list_item_is_a_code_block_inside_the_item():
    out = render_markdown("- item\n  ```py\n  x = 1\n  ```\n- two")
    assert out.startswith('<ul><li>item<div class="ui-code-block">')
    assert "```" not in out
    assert out.endswith("</div></li><li>two</li></ul>")


def test_markdown_ordered_list_keeps_the_number_it_starts_at():
    out = render_markdown("1. a\n\ntext\n\n3. c\n4. d")
    assert out == '<ol><li>a</li></ol><p>text</p><ol start="3"><li>c</li><li>d</li></ol>'


def test_markdown_lazy_continuation_line_continues_the_list_item():
    assert render_markdown("- first\nlazy line\n- second") == "<ul><li>first lazy line</li><li>second</li></ul>"


def test_a_fence_between_blank_lines_stays_inside_its_list_item():
    out = render_markdown("1. a\n\n   ```python\n   x = 1\n   ```\n\n2. b")
    assert out.count("<ol") == 1
    assert out.startswith('<ol><li>a<div class="ui-code-block">')
    assert out.endswith("</div></li><li>b</li></ol>")


def test_blocks_indented_to_the_item_after_a_blank_line_continue_it():
    assert render_markdown("- a\n\n  more\n\n- b") == "<ul><li>a<p>more</p></li><li>b</li></ul>"
    nested = render_markdown("- a\n\n  - n1\n  - n2\n\n- b")
    assert nested == "<ul><li>a<ul><li>n1</li><li>n2</li></ul></li><li>b</li></ul>"


def test_a_line_that_is_not_indented_after_a_blank_line_ends_the_list():
    assert render_markdown("- a\n\nafter") == "<ul><li>a</li></ul><p>after</p>"
    assert render_markdown("- a\n\n- b\n\nafter") == "<ul><li>a</li><li>b</li></ul><p>after</p>"
