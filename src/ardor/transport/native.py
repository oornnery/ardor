"""Modo nativo: janela do pywebview, sem servidor e sem porta.

JS → Python pelo `js_api` (`ready`, `event`, `rows`); Python → JS por `evaluate_js`. É a ponte da V1 do
Pinga: o clique chega na tela em ~9 ms (medido no spike).
"""

from __future__ import annotations

import json
import os
import sys
import time
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

if sys.platform.startswith("linux"):
    os.environ.setdefault("QT_API", "pyside6")

import webview
import webview.menu as wm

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
        if self.win is not None:
            self.win.evaluate_js(f"window.UI && window.UI.receive({json.dumps(message)})")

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


def run_native(
    app: App[Any], *, smoke: float | None = None, driver: Callable[[NativeTransport], None] | None = None
) -> State:
    """Abre a janela e roda até ela fechar. `driver(transport)` roda numa thread com a janela aberta (testes)."""
    transport = NativeTransport()
    session = Session(app, transport)
    menus: tuple[Menu, ...] = app.menu
    transport.win = webview.create_window(
        app.title,
        STATIC.joinpath("index.html").as_uri(),
        js_api=Bridge(session),
        width=app.size[0],
        height=app.size[1],
        min_size=app.min_size,
        menu=_menu(menus, session) if menus else [],
        background_color="#0a0a0a" if app.theme == "dark" else "#ffffff",
    )
    gui = "qt" if sys.platform.startswith("linux") else None
    if smoke is not None:
        driver = partial(_smoke, seconds=smoke)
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
