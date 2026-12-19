"""Consertos pequenos da lib: Separator vertical, Avatar(size), tamanhos, ToggleGroup(required), Markdown em
linha nas descrições e a barra lateral que rola até o item ativo (esta última, na janela nativa)."""

import json
import os
import subprocess
import sys
import textwrap

import pytest

from ardor import (
    Alert,
    App,
    Avatar,
    Card,
    Checkbox,
    Dialog,
    Drawer,
    Empty,
    Fieldset,
    Input,
    Item,
    PageHeader,
    Row,
    SearchButton,
    Separator,
    Sheet,
    State,
    Switch,
    Text,
    ToggleGroup,
)
from ardor.testing import Tester


class Demo(State):
    name: str = ""
    mode: str = "a"


def mount(build) -> Tester:
    """Monta a view que `build()` devolve (os nós com estado precisam nascer dentro dela)."""

    def view(s: Demo):
        yield from build()

    return Tester(App(Demo(), view))


# ---------------------------------------------------------------- 1. Separator vertical


def test_separator_vertical_sends_orientation():
    t = mount(lambda: [Row(Text("a"), Separator(orientation="vertical", key="v"), Text("b")), Separator(key="h")])
    assert t.find("v").props["orientation"] == "vertical"
    assert "orientation" not in t.find("h").props


def test_separator_rejects_unknown_orientation():
    with pytest.raises(ValueError, match="orientation"):
        Separator(orientation="diagonal")  # ty: ignore[invalid-argument-type]


# ---------------------------------------------------------------- 2. Avatar(size)


@pytest.mark.parametrize("size", ["sm", "md", "lg", 12, 7.5])
def test_avatar_size_accepted(size):
    t = mount(lambda: [Avatar(name="Ana Souza", size=size, key="a")])
    assert t.find("a").props["size"] == size
    assert t.find("a").props["initials"] == "AS"


def test_avatar_default_is_md_and_rejects_bad_size():
    assert mount(lambda: [Avatar(name="Ana", key="a")]).find("a").props["size"] == "md"
    for bad in ("xl", True, None):
        with pytest.raises(ValueError, match="size"):
            Avatar(name="Ana", size=bad)  # ty: ignore[invalid-argument-type]


# ---------------------------------------------------------------- 3. width/height


def test_width_and_height_pass_through_for_number_and_text():
    t = mount(
        lambda: [SearchButton(width=18, key="n"), SearchButton(width="18rem", key="s"), Card(height="50%", key="c")]
    )
    assert t.find("n").props["width"] == 18
    assert t.find("s").props["width"] == "18rem"
    assert t.find("c").props["height"] == "50%"


# ---------------------------------------------------------------- 4. ToggleGroup(required)

OPTIONS = [("a", "A"), ("b", "B")]


def test_toggle_group_required_flag_only_for_single_choice():
    t = mount(
        lambda: [
            ToggleGroup(Demo.mode, OPTIONS, required=True, key="r"),
            ToggleGroup(Demo.mode, OPTIONS, key="d"),
            ToggleGroup([], OPTIONS, multi=True, required=True, key="m"),
        ]
    )
    assert t.find("r").props["required"] is True
    assert "required" not in t.find("d").props
    assert "required" not in t.find("m").props


# ---------------------------------------------------------------- 5. Markdown em linha


def test_marked_description_gets_escaped_html_plain_text_stays_plain():
    t = mount(
        lambda: [
            Switch(False, "Som", description="Usa `ffmpeg` e **negrito**", key="sw"),
            Switch(False, "Mudo", description="Texto puro, sem marcação", key="plain"),
            Checkbox(False, "Ok", description="veja [docs](https://x.dev)", key="cb"),
            Input(Demo.name, description="<b>não</b> `código`", key="in"),
            Card(title="T", description="*itálico*", key="card"),
            Fieldset(legend="L", description="`x`", key="fs"),
        ]
    )
    assert t.find("sw").props["description_html"] == "Usa <code>ffmpeg</code> e <strong>negrito</strong>"
    assert "description_html" not in t.find("plain").props
    assert t.find("plain").props["description"] == "Texto puro, sem marcação"
    assert 'href="https://x.dev"' in t.find("cb").props["description_html"]
    assert t.find("in").props["description_html"] == "&lt;b&gt;não&lt;/b&gt; <code>código</code>"
    assert t.find("card").props["description_html"] == "<em>itálico</em>"
    assert t.find("fs").props["description_html"] == "<code>x</code>"


def test_alert_title_and_text_markup_is_escaped():
    t = mount(
        lambda: [
            Alert("Use `uv`", "<script>alert(1)</script> e **isso**", key="al"),
            Alert("Simples", "sem marcação", key="plain"),
            Alert("Link", "[x](javascript:alert(1))", key="bad"),
        ]
    )
    assert t.find("al").props["title_html"] == "Use <code>uv</code>"
    assert t.find("al").props["text_html"] == "&lt;script&gt;alert(1)&lt;/script&gt; e <strong>isso</strong>"
    assert "title_html" not in t.find("plain").props
    assert "text_html" not in t.find("plain").props
    assert "<a " not in str(t.find("bad").props.get("text_html", ""))


def test_item_empty_pageheader_and_modals_mark_up_title_and_description():
    t = mount(
        lambda: [
            Item(title="Use `uv`", description="<b>x</b> e **y**", key="item"),
            Item(title="Simples", description="sem marcação", key="plain"),
            Empty(title="Nada *aqui*", description="Rode `uv sync`", key="empty"),
            PageHeader("Contas `SIP`", description="**Ramais**", key="ph"),
            Dialog(title="Apagar `x`", description="*certo?*", key="dlg"),
            Sheet(title="Painel `a`", description="**b**", key="sheet"),
            Drawer(title="Filtro `c`", description="*d*", key="drawer"),
        ]
    )
    title, desc = t.find("item").children[0].children
    assert title.props["text_html"] == "Use <code>uv</code>"
    assert desc.props["text_html"] == "&lt;b&gt;x&lt;/b&gt; e <strong>y</strong>"
    assert all("text_html" not in n.props for n in t.find("plain").children[0].children)
    assert t.find("dlg").props["title_html"] == "Apagar <code>x</code>"
    assert t.find("sheet").props["description_html"] == "<strong>b</strong>"
    assert t.find("drawer").props["description_html"] == "<em>d</em>"
    assert t.find("empty").props["title_html"] == "Nada <em>aqui</em>"
    assert t.find("ph").props["description_html"] == "<strong>Ramais</strong>"


# ---------------------------------------------------------------- JS na janela nativa

NATIVE = textwrap.dedent("""
    import json, os, sys, traceback
    from ardor import *
    from ardor.transport.native import run_native

    class S(State):
        mode: str = "a"
        picked: str = "a"

    def view(s):
        with Row(css={"height": "100vh"}):
            with Sidebar(title="Menu"):
                for i in range(40):
                    yield NavItem(f"Item {i}", active=(i == 30), key=f"n{i}")
            with Column(pad=4, gap=3):
                with Row(key="row"):
                    yield Text("a")
                    yield Separator(orientation="vertical", key="sep")
                    yield Text("b", css={"height": "3rem"})
                yield Avatar(name="Ana Souza", size="lg", key="lg")
                yield Avatar(name="Ana Souza", size=12, key="n12")
                yield Avatar(name="Ana Souza", key="md")
                yield SearchButton(width=18, key="sb")
                yield ToggleGroup(S.picked, [("a", "A"), ("b", "B")], required=True, key="tg")
                yield Switch(False, "Som", description="Usa `ffmpeg` e <b>x</b>", key="sw")
                yield Alert("Use `uv`", "texto", key="al")

    result = {}

    def drive(transport):
        import time
        win = transport.win
        def js(code):
            return win.evaluate_js(code)
        def until(cond, timeout=10):
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                try:
                    if js(cond):
                        return
                except Exception:
                    pass
                time.sleep(0.05)
            raise AssertionError(cond)
        try:
            until("document.querySelectorAll('.ui-nav-item').length === 40")
            until("document.querySelector('.ui-nav-item.active').getBoundingClientRect().bottom <= "
                  "document.querySelector('.ui-sidebar-body').getBoundingClientRect().bottom + 1")
            assert js("document.scrollingElement.scrollTop") == 0
            vsep = "document.querySelector('hr.ui-separator.vertical')"
            assert js(vsep + ".getAttribute('aria-orientation')") == "vertical"
            sep = js(vsep + ".getBoundingClientRect().height")
            assert sep >= 40, sep
            avatars = js("[...document.querySelectorAll('.ui-avatar')].map(e => e.getBoundingClientRect().width)")
            assert avatars == [40, 48, 32], avatars
            assert js("document.querySelector('.ui-search-button').getBoundingClientRect().width") == 72
            pressed = "document.querySelector('.ui-togglegroup .ui-toggle[aria-label=A]').getAttribute('aria-pressed')"
            assert js(pressed) == "true"
            js("document.querySelector('.ui-togglegroup .ui-toggle[aria-label=A]').click()")
            time.sleep(0.4)
            assert js(pressed) == "true", "required: clicar no ativo não desmarca"
            desc = "document.querySelector('.ui-switch-desc')"
            assert js(desc + ".innerHTML") == "Usa <code>ffmpeg</code> e &lt;b&gt;x&lt;/b&gt;"
            assert js("document.querySelector('.ui-alert-title code').textContent") == "uv"
            result["ok"] = True
        except Exception as exc:
            result.update(ok=False, error=f"{type(exc).__name__}: {exc}", trace=traceback.format_exc(limit=3))
        finally:
            transport.close()

    run_native(App(S(), view), driver=drive, headless=True)
    print(json.dumps(result))
""")


@pytest.mark.native
@pytest.mark.skipif(
    not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")) and sys.platform == "linux",
    reason="precisa de uma tela",
)
def test_renderer_fixes_in_native_window():
    done = subprocess.run(  # noqa: S603  roda o próprio projeto
        [sys.executable, "-c", NATIVE], capture_output=True, text=True, timeout=120, check=False
    )
    lines = [line for line in done.stdout.splitlines() if line.startswith("{")]
    assert lines, f"sem resposta:\n{done.stdout[-1500:]}\n{done.stderr[-1500:]}"
    result = json.loads(lines[-1])
    assert result.get("ok"), result.get("error", "") + "\n" + result.get("trace", "")


def test_button_to_navigates() -> None:
    from ardor import App, Button, State, Text

    class S(State):
        pass

    def home(s: S):
        yield Button("ir", to="other", key="go")

    def other(s: S):
        yield Text("outra")

    t = Tester(App(S(), pages={"home": home, "other": other}))
    t.click("go")
    assert t.page == "other"


def test_theme_toggle_on_change_gets_a_validated_mode() -> None:
    from ardor import App, State, ThemeToggle

    class S(State):
        mode: str = ""

        def themed(self, mode: str) -> None:
            self.mode = mode

    def view(s: S):
        yield ThemeToggle(on_change=S.themed, key="t")

    t = Tester(App(S(), view))
    t.send("t", "change", "dark")
    assert t.state.mode == "dark"
    t.send("t", "change", "<script>")
    assert t.state.mode == "dark"  # recusado: o handler nem roda


def test_appearance_on_change_gets_a_validated_look() -> None:
    from ardor import App, Appearance, Look, State

    class S(State):
        look: Look = Look()

        def restyle(self, look: Look) -> None:
            self.look = look

    def view(s: S):
        yield Appearance(S.look, on_change=S.restyle, key="a")

    t = Tester(App(S(), view))
    t.send("a", "change", {"mode": "dark"})
    assert t.state.look.mode == "dark"
    t.send("a", "change", {"mode": "dark", "radius": "999px"})
    assert t.state.look == Look(mode="dark")  # fora das opções: recusado
