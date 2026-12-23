"""Native scenario for the `CodeEditor` options: its own suggestions, Vim keys and the colours of every language."""

from __future__ import annotations

import time
from typing import Any

from native_code_editor import VIEW, doc_js, key_js, type_js

from ardor import App, Button, CodeEditor, State, Text
from ardor.showcase.pages.embeds.code_samples import SAMPLES

LIST = "document.querySelectorAll('.cm-tooltip-autocomplete li').length"
LABELS = "[...document.querySelectorAll('.cm-tooltip-autocomplete .cm-completionLabel')].map((e) => e.textContent)"
COLOURS = (
    "new Set([...document.querySelectorAll('[data-key=ed] .cm-line span[class]')]"
    ".map((e) => getComputedStyle(e).color + getComputedStyle(e).fontWeight + getComputedStyle(e).fontStyle)).size"
)
VIM = f"ArdorCM.getCM({VIEW})?.state.vim"


class Options(State):
    text: str = "order_total = 1\n"
    lang: str = "python"
    auto: bool = True
    vim: bool = False
    saved: str = ""

    def switch_auto(self) -> None:
        self.auto = not self.auto

    def switch_vim(self) -> None:
        self.vim = not self.vim

    def show(self, lang: str) -> None:
        self.lang, self.text = lang, SAMPLES[lang][2]

    def save(self, text: str) -> None:
        self.saved = text


def options_view(s: Options):
    yield Button("auto", on_click=Options.switch_auto, key="auto")
    yield Button("vim", on_click=Options.switch_vim, key="vim")
    for lang in SAMPLES:
        yield Button(lang or "plain", on_click=Options.show, value=lang, key=f"lang-{lang}")
    yield Text(s.saved, key="saved")
    yield Text(f"{s.auto} {s.vim}", key="flags")
    yield CodeEditor(
        Options.text, key="ed", language=s.lang, autocomplete=s.auto, vim=s.vim, on_save=Options.save, height="14rem"
    )


def code_options_app() -> App[Any]:
    return App(Options(), options_view)


def flags(page: Any, text: str) -> None:
    page.until(f"document.querySelector('[data-key=flags]').textContent === {text!r}")


def suggestions(page: Any) -> None:
    page.js(type_js("order", at="doc.length"))
    page.until(f"{LIST} > 0")
    assert "order_total" in page.js(LABELS), "Python suggests the names of the text"
    page.js(key_js("Escape", 27))
    page.until(f"{LIST} === 0")
    page.click("[data-key=auto]")
    flags(page, "False False")
    page.js(type_js("_", at="doc.length"))
    page.js(key_js(" ", 32, ctrl=True))
    time.sleep(0.5)
    assert page.js(LIST) == 0, "autocomplete=False shows no list, not even with Ctrl+Space"
    page.click("[data-key=auto]")
    flags(page, "True False")
    page.click("[data-key=lang-toml]")  # no source of its own: the words of the text
    page.until(f"{doc_js()} === {SAMPLES['toml'][2]!r}")
    page.js(type_js("tot", at="doc.length"))
    page.until(f"{LIST} > 0")
    assert page.js(LABELS) == ["total"]
    page.js(key_js("Escape", 27))
    page.until(f"{LIST} === 0")


def keywords(page: Any) -> None:
    """A language that only lists its keywords suggests them, and a word with an accent is one word."""
    time.sleep(0.5)  # the typed text goes to Python first
    page.click("[data-key=lang-shell]")
    page.until(f"{doc_js()} === {SAMPLES['shell'][2]!r}")
    page.js(type_js("descrição=1\nwhi", at="doc.length"))
    page.until(f"{LIST} > 0")
    assert "while" in page.js(LABELS)
    page.js(key_js("Escape", 27))
    page.until(f"{LIST} === 0")
    page.js(type_js("\ndescriç", at="doc.length"))
    page.until(f"{LIST} > 0")
    assert page.js(LABELS) == ["descrição"]
    page.js(key_js("Escape", 27))
    page.until(f"{LIST} === 0")


def vim_keys(page: Any) -> None:
    time.sleep(0.5)  # the typed text goes to Python first
    page.click("[data-key=lang-python]")
    page.until(f"{doc_js()} === {SAMPLES['python'][2]!r}")
    page.click("[data-key=vim]")
    page.until(f"!!{VIM} && !!document.querySelector('.cm-vim-panel')")
    page.js(f"{VIEW}.focus(); {VIEW}.dispatch({{selection: {{anchor: 0}}}})")
    for _ in range(2):
        page.js(key_js("d", 68))
    rest = SAMPLES["python"][2].split("\n", 1)[1]
    page.until(f"{doc_js()} === {rest!r}")  # dd took the first line
    page.js(key_js("i", 73))
    page.until(f"{VIM}.insertMode")
    page.js(key_js("Escape", 27))
    page.until(f"!{VIM}.insertMode")
    page.js(f"ArdorCM.Vim.handleEx(ArdorCM.getCM({VIEW}), 'w')")
    page.until(f"document.querySelector('[data-key=saved]').textContent === {rest!r}")
    page.click("[data-key=vim]")
    page.until("!document.querySelector('.cm-vim-panel')")
    assert page.js(doc_js()) == rest, "turning Vim off keeps the text"


def code_options(page: Any) -> dict[str, Any]:
    page.until(f"!!document.querySelector('[data-key=ed]')?._cm && {doc_js()} === 'order_total = 1\\n'")
    suggestions(page)
    keywords(page)
    vim_keys(page)
    time.sleep(0.5)  # nothing typed is on its way to Python
    counts, plain = {}, []
    for lang, (_label, _file, text) in SAMPLES.items():
        page.click(f"[data-key='lang-{lang}']")
        page.until(f"{doc_js()} === {text!r}")
        time.sleep(0.05)
        counts[lang] = page.js(COLOURS)
        if (counts[lang] > 1) != bool(lang):
            plain.append(lang)
    assert not plain, f"languages without colours: {plain} in {counts}"
    return counts
