"""Roda um exemplo na janela nativa de verdade, clica pelo JS e confere a tela. Um cenário por processo.

    uv run python tests/native_driver.py todo        # imprime {"ok": true, ...} em JSON
    uv run python tests/native_driver.py bench-counter

Usado por tests/test_native.py (`uv run pytest -m native`). Cada passo espera a ida e volta ao Python.
"""

from __future__ import annotations

import importlib.util
import json
import os
import statistics
import sys
import time
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ardor import App, State
from ardor.transport.native import NativeTransport, run_native

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
POLL_S = 0.02
BENCH_CLICKS = 150


class Page:
    def __init__(self, transport: NativeTransport) -> None:
        assert transport.win is not None
        self.win = transport.win

    def js(self, code: str) -> Any:
        return self.win.evaluate_js(code)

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

    def bench(self, click_js: str) -> dict[str, float]:
        """Tempo do clique até o DOM mudar (ida ao Python, diff, patch aplicado), em ms."""
        self.js(f"""
            window.__bench = {{times: [], done: false}};
            (async () => {{
              const root = document.getElementById('root');
              for (let i = 0; i < {BENCH_CLICKS}; i++) {{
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


SCENARIOS: dict[str, tuple[str, Callable[[Page], dict[str, Any]]]] = {
    "todo": ("todo", todo),
    "debounce": ("todo", debounce),
    "dashboard": ("dashboard", dashboard),
    "gallery-layout": ("gallery_layout", gallery_layout),
    "gallery-inputs": ("gallery_inputs", gallery_inputs),
    "bench-counter": ("counter", bench_counter),
    "bench-dashboard": ("dashboard", bench_dashboard),
}


def _load_app(example: str) -> App[Any]:
    spec = importlib.util.spec_from_file_location(f"example_{example}", EXAMPLES / f"{example}.py")
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    states = [
        v for v in vars(module).values() if isinstance(v, type) and issubclass(v, State) and v.__module__ == spec.name
    ]
    state = states[-1](hosts=module._seed()) if example == "dashboard" else states[-1]()
    return App(state, module.view, menu=getattr(module, "MENU", ()))


def main() -> None:
    example, scenario = SCENARIOS[sys.argv[1]]
    result: dict[str, Any] = {"scenario": sys.argv[1]}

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
