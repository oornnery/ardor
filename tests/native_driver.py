"""Roda um exemplo na janela nativa de verdade, clica pelo JS e confere a tela. Um cenário por processo.

    uv run python tests/native_driver.py todo        # imprime {"ok": true, ...} em JSON
    uv run python tests/native_driver.py bench-counter

Usado por tests/test_native.py (`uv run pytest -m native`). Cada passo espera a ida e volta ao Python.
"""

from __future__ import annotations

import gc
import importlib.util
import json
import os
import statistics
import sys
import time
import traceback
import tracemalloc
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ardor import Alert, App, Button, Column, Dialog, Field, FileDrop, Input, Popover, State, Text
from ardor.transport.native import NativeTransport, run_native

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
POLL_S = 0.02
BENCH_CLICKS = 150
KEYS = 30
MAX_PY_GROWTH_KB = 256  # medido: ~100 KB em 2000 eventos; o vazamento do evaluate_js do pywebview dava 400 a 750 KB
MEM_CHUNK = 500  # cliques entre uma medição de memória e a próxima


class Page:
    def __init__(self, transport: NativeTransport) -> None:
        assert transport.win is not None
        self.win = transport.win

    def js(self, code: str) -> Any:
        try:
            return self.win.evaluate_js(code)
        finally:  # o evaluate_js do pywebview 6.2 nunca apaga o item de `_callbacks`: sem isto o driver incha a medição
            for key in [k for k, v in self.win._callbacks.items() if v is None]:
                del self.win._callbacks[key]

    def until(self, condition: str, timeout: float = 5.0) -> Any:
        deadline = time.monotonic() + timeout
        last_error = ""
        while time.monotonic() < deadline:
            try:
                value = self.js(condition)
            except Exception as exc:  # o elemento ainda não existe: continua esperando
                value, last_error = None, str(exc)[:200]
            if value:
                return value
            time.sleep(POLL_S)
        raise AssertionError(f"não aconteceu em {timeout:.0f} s: {condition} {last_error}".strip())

    def click(self, selector: str) -> None:
        self.js(f"document.querySelector({json.dumps(selector)}).click()")

    def click_text(self, selector: str, text: str) -> None:
        self.js(
            f"[...document.querySelectorAll({json.dumps(selector)})]"
            f".find(e => e.textContent.trim() === {json.dumps(text)}).click()"
        )

    def type(self, selector: str, text: str, index: int = 0) -> None:
        self.js(
            f"(() => {{ const el = document.querySelectorAll({json.dumps(selector)})[{index}]; el.focus();"
            f" el.value = {json.dumps(text)}; el.dispatchEvent(new Event('input', {{bubbles: true}})); }})()"
        )

    def key(self, selector: str, key: str) -> None:
        self.js(
            f"document.querySelector({json.dumps(selector)})"
            f".dispatchEvent(new KeyboardEvent('keydown', {{key: {json.dumps(key)}, bubbles: true}}))"
        )

    def texts(self, selector: str) -> list[str]:
        return self.js(f"[...document.querySelectorAll({json.dumps(selector)})].map(e => e.textContent.trim())")

    def bench(self, click_js: str, clicks: int = BENCH_CLICKS) -> dict[str, float]:
        """Tempo do clique até o DOM mudar (ida ao Python, diff, patch aplicado), em ms."""
        self.js(f"""
            window.__bench = {{times: [], done: false}};
            (async () => {{
              const root = document.getElementById('root');
              for (let i = 0; i < {clicks}; i++) {{
                const changed = new Promise(ok => {{
                  const mo = new MutationObserver(() => {{ mo.disconnect(); ok(); }});
                  mo.observe(root, {{subtree: true, childList: true, characterData: true, attributes: true}});
                }});
                const t0 = performance.now();
                ({click_js})(i);
                // um clique que não muda nada não pode travar a medição: desiste em 2 s (e o p95 acusa)
                await Promise.race([changed, new Promise(r => setTimeout(r, 2000))]);
                window.__bench.times.push(performance.now() - t0);
                await new Promise(r => setTimeout(r, 5));
              }}
              window.__bench.done = true;
            }})();
            true
        """)
        self.until("window.__bench && window.__bench.done", timeout=60)
        times = sorted(self.js("window.__bench.times"))
        return {
            "p50_ms": round(statistics.median(times), 1),
            "p95_ms": round(times[int(len(times) * 0.95) - 1], 1),
            "max_ms": round(times[-1], 1),
            "clicks": len(times),
        }


# ---------------------------------------------------------------- apps só das medições


class Typing(State):
    text: Field = Field()


def typing_view(s: Typing):
    yield Input(s.text, key="entry")
    yield Text(s.text.value, key="echo")


class Rotor(State):
    items: tuple[str, ...] = tuple(f"item {i}" for i in range(20))
    turns: int = 0

    def rotate(self) -> None:
        self.turns += 1
        self.items = (*self.items[1:], f"item {self.turns + 19}")


def rotor_view(s: Rotor):
    yield Button("girar", on_click=Rotor.rotate, key="rotate")
    yield Column(*(Text(t) for t in s.items))


class Dropzone(State):
    got: tuple[str, ...] = ()

    def picked(self, paths: tuple[str, ...]) -> None:
        self.got = tuple(paths)


def dropzone_view(s: Dropzone):
    yield FileDrop(on_pick=Dropzone.picked, types=("Imagens (*.png)",), key="zone")
    yield Text(", ".join(s.got), key="echo")


class Motion(State):
    dialog: bool = False
    popover: bool = False
    alert: bool = True
    gone: bool = True

    def toggle_dialog(self) -> None:
        self.dialog = not self.dialog

    def toggle_alert(self) -> None:
        self.alert = not self.alert

    def drop_gone(self) -> None:
        self.gone = False


def motion_view(s: Motion):
    yield Button("abrir", on_click=Motion.toggle_dialog, key="open-dialog")
    yield Button("alternar aviso", on_click=Motion.toggle_alert, key="toggle-alert")
    yield Button("tirar", on_click=Motion.drop_gone, key="drop-gone")
    yield Dialog(Text("Dentro"), open=Motion.dialog, title="Teste", key="dlg")
    yield Popover(Text("Painel"), trigger_text="Mais", open=Motion.popover, key="pop")
    if s.alert:
        yield Alert("Aviso", "sai com fade", key="alert")
    if s.gone:
        yield Dialog(Text("Removível"), open=True, title="Removível", key="gone")


def windows_app() -> App[Any]:
    module = _import_example("windows")
    return App(module.Board(), module.view, windows=module.WINDOWS, title="Janelas", frameless=True)


def showcase_app() -> App[Any]:
    sys.path.insert(0, str(EXAMPLES))
    return importlib.import_module("showcase.app").build_app()  # pelo nome: o ty não enxerga examples/


LOCAL_APPS: dict[str, Callable[[], App[Any]]] = {
    "showcase": showcase_app,
    "typing": lambda: App(Typing(), typing_view),
    "rotor": lambda: App(Rotor(), rotor_view),
    "dropzone": lambda: App(Dropzone(), dropzone_view),
    "windows": windows_app,
    "motion": lambda: App(Motion(), motion_view),
}


def rss_mb() -> float:
    """Memória residente deste processo (o Python da app; o Chromium é outro processo), em MB."""
    with open("/proc/self/status", encoding="utf-8") as status:
        kb = next(int(line.split()[1]) for line in status if line.startswith("VmRSS:"))
    return round(kb / 1024, 1)


# ---------------------------------------------------------------- cenários


def todo(page: Page) -> dict[str, Any]:
    page.until("document.querySelector('input')")
    page.type("input", "Pagar luz")
    page.key("input", "Enter")
    page.until("[...document.querySelectorAll('.ui-checkbox-label')].some(e => e.textContent === 'Pagar luz')")
    assert page.js("document.querySelector('input').value") == "", "o campo deveria limpar"
    page.click(".ui-checkbox")  # marca a 1ª tarefa como concluída
    page.until("document.querySelector('.ui-checkbox').checked")
    page.click_text(".ui-button", "Limpar concluídas")
    page.until("document.querySelector('dialog[open]')")
    page.click_text("dialog[open] button", "Apagar")
    page.until("[...document.querySelectorAll('.ui-toast')].some(t => t.textContent.includes('apagadas'))")
    return {"tasks": page.texts(".ui-checkbox-label")}


def debounce(page: Page) -> dict[str, Any]:
    """Com debounce, três teclas viram um só envio; Enter manda o pendente na hora."""
    page.until("document.querySelector('input')")
    page.js(
        "(() => { const w = document.querySelector('input').closest('.ui-field'); w._node.p.debounce = 300;"
        " window.sent = []; const emit = UI.emit;"
        " UI.emit = (...a) => { sent.push(a.slice(1)); return emit(...a); }; })()"
    )
    for text in ("a", "ab", "abc"):
        page.type("input", text)
    assert page.js("sent.length") == 0, "o envio devia esperar"
    page.until("sent.length === 1", timeout=2)
    assert page.js("sent[0][1]") == "abc"
    page.type("input", "abcd")
    page.key("input", "Enter")
    assert page.js("sent.slice(1).map(s => s[0])") == ["change", "submit"], "Enter manda o pendente antes do submit"
    return {}


def dashboard(page: Page) -> dict[str, Any]:
    page.until("document.querySelectorAll('.ui-card').length >= 7")
    page.click('button[title="Novo servidor"]')
    page.until("document.querySelector('dialog[open] input')")
    page.type("dialog[open] input", "backup", 0)
    page.type("dialog[open] input", "10.0.0.99", 1)
    page.click_text("dialog[open] .ui-button", "Adicionar")
    page.until("!document.querySelector('dialog[open]')")
    page.until("[...document.querySelectorAll('.ui-card-title')].some(e => e.textContent === 'backup')")
    page.click_text("[role=tab]", "Tabela")
    page.until("document.querySelectorAll('.ui-table-body [role=row]').length === 5")
    page.js("[...document.querySelectorAll('.ui-table-sort')].find(b => b.textContent.startsWith('Nome')).click()")
    page.until("document.querySelector('.ui-table-body [role=row]').textContent.startsWith('api')")
    page.js("document.querySelectorAll('.ui-table-body [role=row]')[1].click()")
    page.until("[...document.querySelectorAll('.ui-text')].some(e => e.textContent === 'Selecionado: backup')")
    return {"rows": page.texts(".ui-table-body [role=row]")}


def gallery_layout(page: Page) -> dict[str, Any]:
    page.until("document.querySelector('[role=tab]')")
    page.click_text("[role=tab]", "Layout")
    page.until(
        "[...document.querySelectorAll('[role=tab]')].find(t => t.textContent === 'Layout')"
        ".getAttribute('aria-selected') === 'true'"
    )
    page.until("document.querySelector('[role=separator][aria-valuenow]')")
    before = page.js("document.querySelector('[role=separator][aria-valuenow]').getAttribute('aria-valuenow')")
    page.key("[role=separator][aria-valuenow]", "ArrowRight")
    page.until(
        f"document.querySelector('[role=separator][aria-valuenow]').getAttribute('aria-valuenow') !== '{before}'"
    )
    for _ in range(2):  # abrir, fechar com Esc e abrir de novo: o campo ligado voltou a False no Python
        page.click('button[title="Diálogo"]')
        page.until("document.querySelector('dialog.ui-modal[open]')")
        page.js("document.querySelector('dialog.ui-modal[open]').close()")
        page.until("!document.querySelector('dialog.ui-modal[open]')")
        time.sleep(0.2)
    return {"ratio_before": before}


def gallery_inputs(page: Page) -> dict[str, Any]:
    page.until("document.querySelector('[aria-haspopup=listbox]')")
    first = page.js("document.querySelector('[aria-haspopup=listbox]').textContent")
    page.key("[aria-haspopup=listbox]", "ArrowDown")
    page.until("document.querySelector('[aria-haspopup=listbox]').getAttribute('aria-expanded') === 'true'")
    page.key("[aria-haspopup=listbox]", "ArrowDown")
    page.key("[aria-haspopup=listbox]", "Enter")
    page.until(f"document.querySelector('[aria-haspopup=listbox]').textContent !== {json.dumps(first)}")
    page.click_text("[role=tab]", "Dados")  # a tabela vive na segunda aba
    page.until("document.querySelector('.ui-table')")
    page.js(
        "document.querySelector('.ui-table').scrollIntoView();"
        " document.querySelector('.ui-table-body').scrollTop = 40 * 30000"
    )
    page.until("[...document.querySelectorAll('.ui-table-body [role=row]')].some(r => r.textContent.includes('30001'))")
    page.js(
        "[...document.querySelectorAll('.ui-table-body [role=row]')].find(r => r.textContent.includes('30001')).click()"
    )
    page.until("[...document.querySelectorAll('.ui-text')].some(e => e.textContent.includes('Servidor 30001'))")
    return {"select_before": first}


def bench_counter(page: Page) -> dict[str, Any]:
    page.until("document.querySelector('button[title=Aumentar]')")
    result = page.bench("() => document.querySelector('button[title=Aumentar]').click()")
    nodes = page.js("document.querySelectorAll('[data-id]').length")
    return {**result, "dom_nodes": nodes}


def bench_dashboard(page: Page) -> dict[str, Any]:
    page.until("document.querySelectorAll('.ui-card').length >= 7")
    # alterna as abas: cada clique remonta a grade de cartões ou a tabela inteira
    tab = (
        "i => [...document.querySelectorAll('[role=tab]')]"
        ".find(t => t.textContent === (i % 2 ? 'Cartões' : 'Tabela')).click()"
    )
    result = page.bench(tab)
    nodes = page.js("document.querySelectorAll('[data-id]').length")
    return {**result, "dom_nodes": nodes}


def _type_burst(page: Page, text: str, gap_ms: int) -> dict[str, Any]:
    """Digita `text` tecla a tecla (um `input` por tecla, `gap_ms` entre elas) e espera o Python devolver tudo."""
    page.js(f"""
        window.__typing = {{done: false, stale: 0, writes: 0, stale_values: []}};
        (async () => {{
          const el = document.querySelector('input');
          const native = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
          let typed = '';
          delete el.value;  // tira o espião da rodada anterior
          Object.defineProperty(el, 'value', {{
            configurable: true,
            get() {{ return native.get.call(this); }},
            set(v) {{  // só o renderizador passa por aqui: escrever o que não é o digitado é um pulo
              window.__typing.writes++;
              if (v !== typed) {{ window.__typing.stale++; window.__typing.stale_values.push([v, typed]); }}
              native.set.call(this, v);
            }},
          }});
          el.focus();
          for (const ch of {json.dumps(text)}) {{
            typed += ch;
            native.set.call(el, typed);  // o navegador deixa o cursor no fim ao digitar
            el.dispatchEvent(new Event('input', {{bubbles: true}}));
            await new Promise(r => setTimeout(r, {gap_ms}));
          }}
          window.__typing.final = typed;
          window.__typing.done = true;
        }})();
        true
    """)
    page.until("window.__typing.done", timeout=30)
    page.until(f"document.querySelector('[data-key=echo]').textContent === {json.dumps(text)}", timeout=10)
    time.sleep(0.3)  # sobra de patches atrasados que ainda poderiam reescrever o campo
    seen = page.js(
        "(() => { const el = document.querySelector('input');"
        " return {value: el.value, start: el.selectionStart, end: el.selectionEnd, ...window.__typing}; })()"
    )
    assert seen["value"] == text, f"o campo ficou {seen['value']!r}, digitado {text!r}"
    assert seen["start"] == seen["end"] == len(text), f"cursor em {seen['start']}-{seen['end']}, devia estar no fim"
    assert seen["stale"] == 0, (
        f"{seen['stale']} escritas antigas no campo (valor, digitado): {seen['stale_values'][:3]}"
    )
    return {"gap_ms": gap_ms, "keys": len(text), "stale_writes": seen["stale"], "renderer_writes": seen["writes"]}


def typing(page: Page) -> dict[str, Any]:
    page.until("document.querySelector('input')")
    text = "".join(chr(ord("a") + i % 26) for i in range(KEYS))
    runs = []
    for gap in (0, 5, 20):  # rajada, digitação muito rápida, digitação rápida
        runs.append(_type_burst(page, text, gap))
        page.js(
            "(() => { const el = document.querySelector('input'); el.value = '';"
            " el.dispatchEvent(new Event('input', {bubbles: true})); })()"
        )
        page.until("document.querySelector('[data-key=echo]').textContent === ''")
    return {"runs": runs}


def _mark(page: Page, events: int) -> dict[str, Any]:
    gc.collect()
    heap = page.js("performance.memory ? performance.memory.usedJSHeapSize : 0") or 0
    return {
        "events": events,
        "py_traced_kb": round(tracemalloc.get_traced_memory()[0] / 1024),
        "py_rss_mb": rss_mb(),
        "js_heap_kb": round(heap / 1024),
        "dom_nodes": page.js("document.getElementsByTagName('*').length"),
    }


def filedrop(page: Page) -> dict[str, Any]:
    """Arrasta e solta um arquivo (evento DOM sintético) na área. O Qt, ao receber o arraste do sistema, grava
    (nome, caminho) em `_dnd_state['paths']`; aqui o teste faz esse passo, e o resto (o `drop` do documento, o alvo,
    `pywebviewFullPath`, a sessão, `on_pick`) é o caminho de verdade. Não cobre o arraste do sistema até o Chromium."""
    import tempfile

    from webview.dom import _dnd_state

    page.until("document.querySelector('.ui-file-drop')")
    page.until(
        "window.pywebview && window.pywebview._eventHandlers && Object.keys(window.pywebview._eventHandlers).length"
    )
    with tempfile.TemporaryDirectory() as tmp:
        good, other = Path(tmp) / "foto.png", Path(tmp) / "nota.txt"
        good.write_bytes(b"\x89PNG")
        other.write_text("x")
        for path in (other, good):
            _dnd_state["paths"].append((path.name, str(path)))  # ty: ignore[missing-union-attribute]
        page.js(
            f"""(() => {{
              const dt = new DataTransfer();
              for (const name of [{json.dumps(other.name)}, {json.dumps(good.name)}])
                dt.items.add(new File(['x'], name));
              const zone = document.querySelector('.ui-file-drop');
              const init = {{dataTransfer: dt, bubbles: true, cancelable: true}};
              const fire = (type) => zone.dispatchEvent(new DragEvent(type, init));
              fire('dragenter'); fire('dragover');
              window.__dropOver = zone.hasAttribute('data-over');
              window.__dropTitle = zone.textContent;
              fire('drop');
            }})()"""
        )
        assert page.js("window.__dropOver"), "a área deveria ficar realçada durante o arrasto"
        assert "Solte" in page.js("window.__dropTitle")
        # o .txt não casa com "Imagens (*.png)": só a foto chega a on_pick
        page.until(f"document.querySelector('[data-key=echo]').textContent === {json.dumps(str(good))}")
        assert not page.js("document.querySelector('.ui-file-drop').hasAttribute('data-over')")
    return {"delivered": 1}


def _memory(page: Page, click_js: str, total: int) -> dict[str, Any]:
    """`total` eventos em lotes; a cada lote anota a memória do Python, do JS e os nós do DOM."""
    page.bench(click_js, clicks=MEM_CHUNK)  # aquecimento: caches, imports preguiçosos e o heap se acomodam
    marks = [_mark(page, 0)]
    for done in range(MEM_CHUNK, total + 1, MEM_CHUNK):
        page.bench(click_js, clicks=MEM_CHUNK)
        marks.append(_mark(page, done))
    first, last = marks[0], marks[-1]
    grew = {k: last[k] - first[k] for k in ("py_traced_kb", "py_rss_mb", "js_heap_kb", "dom_nodes")}
    assert grew["dom_nodes"] == 0, f"o DOM cresceu {grew['dom_nodes']} nós em {total} eventos"
    assert grew["py_traced_kb"] < MAX_PY_GROWTH_KB, f"o Python cresceu {grew['py_traced_kb']} KB em {total} eventos"
    return {"events": total, "growth": grew, "marks": marks}


def mem_counter(page: Page) -> dict[str, Any]:
    page.until("document.querySelector('button[title=Aumentar]')")
    return _memory(page, "() => document.querySelector('button[title=Aumentar]').click()", 2000)


def mem_list(page: Page) -> dict[str, Any]:
    page.until("document.querySelector('[data-key=rotate]')")
    return _memory(page, "() => document.querySelector('[data-key=rotate]').click()", 3000)


def _other_window(page: Page) -> Page:
    """A janela que não é a do `page` (o inspetor), já montada."""
    import webview

    page.until("document.querySelectorAll('.ui-titlebar').length")
    deadline = time.monotonic() + 5
    while len(webview.windows) < 2 and time.monotonic() < deadline:
        time.sleep(POLL_S)
    other = Page.__new__(Page)
    other.win = next(w for w in webview.windows if w is not page.win)
    other.until("document.querySelectorAll('[data-id]').length > 1", timeout=15)
    return other


ERROR_HOOK = """(() => { window.__errs = []; const log = console.error;
  console.error = (...a) => { window.__errs.push(a.map(String).join(' ').slice(0, 300)); log(...a); };
  addEventListener('error', (e) => window.__errs.push('onerror: ' + e.message)); return 1; })()"""
PAGE_PROBE = """(() => { const main = document.querySelector('.ui-page');
  document.querySelector('dialog[open]')?.close();
  const out = {head: main.innerText.slice(0, 60), len: main.innerText.length, top: main.scrollTop,
    errs: window.__errs.splice(0)};
  main.scrollTop = main.scrollHeight; return out; })()"""
MIN_PAGE_TEXT = 80  # caracteres: uma página de verdade tem título, descrição e demo


def showcase_pages(page: Page) -> dict[str, Any]:
    """Clica em cada item da barra lateral, na ordem: toda página desenha, sem erro de JS, e começa no topo
    (cada passo deixa a anterior rolada até o fim)."""
    page.js(ERROR_HOOK)
    count = page.js("document.querySelectorAll('.ui-nav-item').length")
    bad = []
    head = ""
    for index in range(count):
        label = page.js(
            f"(() => {{ const el = document.querySelectorAll('.ui-nav-item')[{index}]; el.click();"
            " return el.textContent.trim(); })()"
        )
        time.sleep(0.15)
        seen = page.js(PAGE_PROBE)
        moved = seen["head"] != head  # um item que abre um diálogo não troca a página
        head = seen["head"]
        if seen["errs"] or seen["len"] < MIN_PAGE_TEXT or (moved and seen["top"] != 0):
            bad.append({"page": label, **seen})
    assert not bad, f"{len(bad)} de {count} páginas com problema: {bad[:3]}"
    return {"pages": count}


def windows(page: Page) -> dict[str, Any]:
    """Abre o inspetor: nasce sem aparecer (headless vale para todas as janelas), segue o estado da principal,
    manda eventos de volta e fecha pelo X da TitleBar, o que a principal fica sabendo."""
    from qtpy.QtGui import QGuiApplication

    labels = page.js("[...document.querySelectorAll('.ui-titlebar-button')].map(b => b.getAttribute('aria-label'))")
    assert labels == ["Minimizar", "Maximizar", "Fechar"], labels
    assert page.js("!!document.querySelector('.ui-titlebar-drag.pywebview-drag-region')")
    page.click_text("button", "Abrir inspetor")
    inspector = _other_window(page)
    platform = QGuiApplication.platformName()
    assert os.environ.get("ARDOR_SHOW") or platform == "offscreen", f"a 2ª janela apareceu na tela ({platform})"
    assert inspector.js("document.querySelector('.ui-titlebar-title').textContent") == "Inspetor"
    page.click("button[aria-label=Aumentar]")
    inspector.until("document.querySelector('.ui-code').textContent.includes('\"count\": 1')")
    inspector.click_text("button", "Zerar daqui")
    page.until("document.querySelector('[data-key=value]').textContent === '0'")
    inspector.click(".ui-titlebar-button.close")
    page.until("[...document.querySelectorAll('button')].some(b => b.textContent.trim() === 'Abrir inspetor')")
    return {"platform": platform}


def motion(page: Page) -> dict[str, Any]:
    """Saídas animadas: o <dialog> e o popover fecham e reabrem; um nó removido sai do DOM e do mapa só depois da
    animação; um nó reinserido durante a saída não duplica; nenhum id sobra em UI.els."""
    page.until("document.querySelector('[data-key=gone]')?.open")  # aberto pela app (open=True)
    page.click("[data-key=drop-gone]")
    page.until("!document.querySelector('[data-key=gone]') && !document.querySelector('dialog[open]')")
    dlg = "document.querySelector('[data-key=dlg]')"
    for _ in range(2):  # abre, fecha pelo X, reabre: o <dialog> só fica display:none no fim da transição
        page.click("[data-key=open-dialog]")
        page.until(f"{dlg}.open && getComputedStyle({dlg}).opacity === '1'")
        page.click("[data-key=dlg] .ui-modal-close")
        page.until(f"getComputedStyle({dlg}).display === 'none'")
    panel = "document.querySelector('[data-key=pop] .ui-popover-panel')"
    for _ in range(2):  # popover: abre e fecha pelo gatilho
        page.click("[data-key=pop] .ui-popover-trigger")
        page.until(f"{panel}.matches(':popover-open') && getComputedStyle({panel}).opacity === '1'")
        page.click("[data-key=pop] .ui-popover-trigger")
        page.until(f"getComputedStyle({panel}).display === 'none'")
    page.click("[data-key=toggle-alert]")  # o aviso sai: some do DOM no fim da animação
    page.until("!document.querySelector('.ui-alert')")
    page.click("[data-key=toggle-alert]")
    page.click("[data-key=toggle-alert]")  # sai e volta dentro da saída: fica um só
    page.click("[data-key=toggle-alert]")
    page.until("document.querySelectorAll('.ui-alert').length >= 1")
    page.until(
        "document.querySelectorAll('.ui-alert').length === 1 && !document.querySelector('.ui-alert[data-state=closed]')"
    )
    page.until("document.querySelectorAll('[data-id]').length === UI.els.size")  # nenhum id órfão no mapa nem no DOM
    return {"nodes": page.js("UI.els.size")}


SCENARIOS: dict[str, tuple[str, Callable[[Page], dict[str, Any]]]] = {
    "todo": ("todo", todo),
    "debounce": ("todo", debounce),
    "dashboard": ("dashboard", dashboard),
    "gallery-layout": ("gallery_layout", gallery_layout),
    "gallery-inputs": ("gallery_inputs", gallery_inputs),
    "bench-counter": ("counter", bench_counter),
    "bench-dashboard": ("dashboard", bench_dashboard),
    "typing": ("typing", typing),
    "filedrop": ("dropzone", filedrop),
    "showcase-pages": ("showcase", showcase_pages),
    "mem-counter": ("counter", mem_counter),
    "mem-list": ("rotor", mem_list),
    "windows": ("windows", windows),
    "motion": ("motion", motion),
}


def _import_example(example: str) -> Any:
    spec = importlib.util.spec_from_file_location(f"example_{example}", EXAMPLES / f"{example}.py")
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _load_app(example: str) -> App[Any]:
    if example in LOCAL_APPS:
        return LOCAL_APPS[example]()
    module = _import_example(example)
    name = module.__name__
    states = [v for v in vars(module).values() if isinstance(v, type) and issubclass(v, State) and v.__module__ == name]
    state = states[-1](hosts=module._seed()) if example == "dashboard" else states[-1]()
    return App(state, module.view, menu=getattr(module, "MENU", ()))


def main() -> None:
    example, scenario = SCENARIOS[sys.argv[1]]
    result: dict[str, Any] = {"scenario": sys.argv[1]}
    if sys.argv[1].startswith("mem-"):
        tracemalloc.start()

    def drive(transport: NativeTransport) -> None:
        try:
            page = Page(transport)
            page.until("document.querySelectorAll('[data-id]').length > 1", timeout=15)
            result.update(scenario(page), ok=True)
        except Exception as exc:  # o relatório vai em JSON para o teste mostrar
            result.update(ok=False, error=f"{type(exc).__name__}: {exc}", trace=traceback.format_exc(limit=3))
        finally:
            transport.close()

    # headless por padrão, para não abrir janela em cima de quem está usando o PC; ARDOR_SHOW=1 mostra
    run_native(_load_app(example), driver=drive, headless=not os.environ.get("ARDOR_SHOW"))
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
