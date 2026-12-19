"""Modo nativo: janela do pywebview, sem servidor e sem porta.

JS → Python pelo `js_api` (`ready`, `event`, `rows`); Python → JS por `evaluate_js`. É a ponte da V1 do
Pinga: o clique chega na tela em ~9 ms (medido no spike).
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

if sys.platform.startswith("linux"):
    os.environ.setdefault("QT_API", "pyside6")

import webview
import webview.menu as wm
from webview.dom import DOMEventHandler

from .. import reload, vendor
from ..components.overlay import MenuItem, MenuSeparator
from ..session import Session
from ..tree import UNSET

if TYPE_CHECKING:
    from ..app import App, Menu
    from ..state import State

STATIC = Path(__file__).resolve().parent.parent / "static"
_DIALOGS = {"open": webview.FileDialog.OPEN, "save": webview.FileDialog.SAVE, "folder": webview.FileDialog.FOLDER}


class Bridge:
    """Só o que o JS pode chamar. Separado da sessão porque o pywebview expõe todo atributo público."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def ready(self) -> None:
        self._session.ready()

    def event(self, node_id: int | str, name: str, data: Any = None) -> None:
        if isinstance(node_id, (int, str)) and isinstance(name, str):  # a ponte recebe dados do JS: confere o tipo
            self._session.event(node_id, name, data)

    def rows(self, node_id: int, start: int, end: int) -> dict[str, Any]:
        if not all(isinstance(v, int) for v in (node_id, start, end)) or end - start > MAX_ROWS:
            return {"rows": [], "count": 0}
        return self._session.rows(node_id, start, end)


MAX_ROWS = 500  # uma fatia de tabela por pedido; o JS pede só o que aparece


class NativeTransport:
    """Implementa o Transport da sessão sobre uma janela do pywebview."""

    def __init__(self) -> None:
        self.win: webview.Window | None = None

    def send(self, message: dict[str, Any]) -> None:
        if message.get("op") == "mount":  # a página é file://: as libs dos extras vão por URL de arquivo
            message = {**message, "vendor": vendor.urls(lambda _, folder: folder.as_uri())}
        if self.win is not None:
            # run_js, não evaluate_js: o evaluate_js do pywebview 6.2 guarda um item em `window._callbacks` por chamada
            # e nunca apaga (~0,3 KB por mensagem); aqui o resultado não interessa
            self.win.run_js(f"window.UI && window.UI.receive({json.dumps(message)})")

    def window(self, action: str, arg: Any) -> None:
        w = self.win
        if w is None:
            return
        match action:
            case "set_title":
                w.set_title(str(arg))
            case "minimize":
                w.minimize()
            case "maximize":
                w.maximize()
            case "restore":
                w.restore()
            case "fullscreen":
                w.toggle_fullscreen()
            case "on_top" | "off_top":
                w.on_top = action == "on_top"

    def file_dialog(self, kind: str, options: dict[str, Any]) -> Any:
        if self.win is None:
            return None
        result = self.win.create_file_dialog(_DIALOGS[kind], **options)
        if not result:
            return None
        if kind == "open":
            return tuple(result)
        return result[0] if isinstance(result, (list, tuple)) else result

    def close(self) -> None:
        if self.win is not None:
            self.win.destroy()


def _menu(items: tuple[Any, ...], session: Session) -> list[Any]:
    from ..app import Menu  # importado aqui: app.py importa este módulo indiretamente

    out: list[Any] = []
    for item in items:
        if isinstance(item, Menu):
            out.append(wm.Menu(item.label, _menu(item.items, session)))
        elif isinstance(item, MenuSeparator):
            out.append(wm.MenuSeparator())
        elif isinstance(item, MenuItem) and item.on_click is not None:
            label = f"{item.text}\t{item.shortcut}" if item.shortcut else item.text  # o Qt mostra o atalho à direita
            out.append(wm.MenuAction(label, _menu_handler(session, item)))
    return out


def _menu_handler(session: Session, item: MenuItem) -> Any:
    def run() -> None:
        session.submit(session.apply_handler, item.on_click, UNSET, item.value)

    return run


def _drop_target(event: Any) -> int | None:
    """O `data-id` do nó em que soltaram (a área `FileDrop`), lido do alvo que o pywebview serializou."""
    target = event.get("target") if isinstance(event, dict) else None
    attrs = target.get("attributes") if isinstance(target, dict) else None
    node_id = attrs.get("data-id") if isinstance(attrs, dict) else None
    return int(node_id) if isinstance(node_id, (str, int)) and str(node_id).isdigit() else None


def drop_handler(session: Session) -> Callable[[Any], None]:
    """Recebe o `drop` do DOM e entrega à sessão os caminhos reais (`pywebviewFullPath`, que o Qt preenche)."""

    def on_drop(event: Any) -> None:
        transfer = event.get("dataTransfer") if isinstance(event, dict) else None
        files = transfer.get("files") if isinstance(transfer, dict) else None
        paths = [f["pywebviewFullPath"] for f in files or () if isinstance(f, dict) and f.get("pywebviewFullPath")]
        node_id = _drop_target(event)
        if paths and node_id is not None:
            session.drop(node_id, paths)

    return on_drop


def _listen_drops(win: webview.Window, session: Session) -> None:
    """Liga o `drop` do documento à sessão; `prevent_default` impede a janela de navegar para o arquivo solto."""
    handler = DOMEventHandler(drop_handler(session), prevent_default=True)

    def attach() -> None:
        win.dom.document.on("drop", handler)

    win.events.loaded += attach


def headless_env() -> None:
    """Prepara o Qt para rodar sem tela. Tem de vir antes de o webview iniciar; só faz algo no Linux."""
    if not sys.platform.startswith("linux"):
        return  # shortcut: sem tela só no Linux/Qt; no Windows/macOS a janela aparece, quando alguém precisar
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_QUICK_BACKEND"] = "software"  # só offscreen sai em branco: o WebEngine precisa dos dois e do flag
    flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
    if "--disable-gpu" not in flags.split():
        os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = f"{flags} --disable-gpu".strip()


def run_native(
    app: App[Any],
    *,
    smoke: float | None = None,
    driver: Callable[[NativeTransport], None] | None = None,
    headless: bool = False,
    screenshot: str | Path | None = None,
) -> State:
    """Abre a janela e roda até ela fechar. `driver(transport)` roda numa thread com a janela aberta (testes).

    `headless` esconde a janela; `screenshot` (que implica headless) salva um PNG da página montada e fecha.
    """
    if headless or screenshot:
        headless_env()
    transport = NativeTransport()
    session = Session(app, transport)
    if app.dev:
        reload.watch(session)
    menus: tuple[Menu, ...] = app.menu
    win = webview.create_window(
        app.title,
        STATIC.joinpath("index.html").as_uri(),
        js_api=Bridge(session),
        width=app.size[0],
        height=app.size[1],
        min_size=app.size if screenshot else app.min_size,  # a foto tem de sair do tamanho pedido
        menu=_menu(menus, session) if menus else [],
        background_color="#0a0a0a" if app.theme == "dark" else "#ffffff",
        confirm_close=app.confirm_close,
    )
    transport.win = win
    if win is not None:
        _listen_drops(win, session)
        win.events.closing += session.close  # on_close roda com a janela ainda aberta
    gui = "qt" if sys.platform.startswith("linux") else None
    if smoke is not None:
        driver = partial(_smoke, seconds=smoke)
    if screenshot is not None:
        driver = partial(_screenshot, path=Path(screenshot))
    if driver is None:
        webview.start(gui=gui, debug=app.dev)
    else:
        webview.start(driver, (transport,), gui=gui)
    session.stop()
    return session.state


def _smoke(transport: NativeTransport, seconds: float) -> None:
    """Abre, espera, confere que a página montou e fecha. Imprime o resultado (para testes de fumaça)."""
    time.sleep(seconds)
    mounted = transport.win.evaluate_js("document.querySelectorAll('[data-id]').length") if transport.win else 0
    print(json.dumps({"mode": "native", "mounted_nodes": mounted, "ok": bool(mounted)}))
    transport.close()


def _screenshot(transport: NativeTransport, path: Path, timeout: float = 15.0) -> None:
    """Espera a página montar, salva um PNG da view e fecha. Imprime o resultado em JSON."""
    win: Any = transport.win
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and not _mounted(win):
        time.sleep(0.05)
    time.sleep(1.0)  # deixa fontes, transições e animações de entrada terminarem antes da foto
    saved: list[bool] = []
    done = threading.Event()

    def grab() -> None:  # roda na thread da GUI: o Qt não deixa tocar widgets de outra
        saved.append(win.native.webview.grab().save(str(path)))
        done.set()

    from qtpy.QtCore import QTimer

    QTimer.singleShot(
        0, win.native, grab
    )  # shortcut: só Qt (Linux); em outras GUIs falta o equivalente, quando precisar
    done.wait(5)
    print(json.dumps({"mode": "native", "screenshot": str(path), "ok": bool(saved and saved[0])}))
    transport.close()


def _mounted(win: Any) -> bool:
    try:
        return int(win.evaluate_js("document.querySelectorAll('[data-id]').length") or 0) > 1
    except Exception:  # a página ainda está carregando
        return False
