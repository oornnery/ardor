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
import webbrowser
from collections.abc import Callable
from functools import partial
from pathlib import Path
from types import FunctionType
from typing import TYPE_CHECKING, Any
from urllib.parse import unquote

if sys.platform.startswith("linux"):
    os.environ.setdefault("QT_API", "pyside6")

import webview
import webview.menu as wm
from webview.dom import DOMEventHandler, _dnd_state

from .. import reload, vendor
from ..components.overlay import MenuItem, MenuSeparator
from ..effects import MAIN
from ..session import Session
from ..tree import UNSET

if TYPE_CHECKING:
    from ..app import App, Menu
    from ..state import State

STATIC = Path(__file__).resolve().parent.parent / "static"
_DIALOGS = {"open": webview.FileDialog.OPEN, "save": webview.FileDialog.SAVE, "folder": webview.FileDialog.FOLDER}


def bridge(session: Session, window: str = MAIN) -> tuple[FunctionType, ...]:
    """As três funções que o JS pode chamar, para `Window.expose`. São funções soltas, não um objeto em `js_api`:
    o pywebview resolve o nome pedido pelo JS com `getattr` encadeado sobre o `js_api`, sem barrar `_`, e de um
    objeto com a sessão guardada a página chegava a `_session.transport.win.gui.os.system`. Funções expostas só
    são achadas pelo nome exato. Uma ponte por janela: os eventos chegam com o nome da janela de onde vieram."""

    def ready() -> None:
        session.ready(window)

    def event(node_id: int | str, name: str, data: Any = None) -> None:
        if isinstance(node_id, (int, str)) and isinstance(name, str):  # a ponte recebe dados do JS: confere o tipo
            session.event(node_id, name, data, window)

    def rows(node_id: int, start: int, end: int) -> dict[str, Any]:
        if not all(isinstance(v, int) for v in (node_id, start, end)) or end - start > MAX_ROWS:
            return {"rows": [], "count": 0}
        return session.rows(node_id, start, end)

    return ready, event, rows


MAX_ROWS = 500  # uma fatia de tabela por pedido; o JS pede só o que aparece


class NativeTransport:
    """Implementa o Transport da sessão sobre uma janela do pywebview."""

    native = True

    def __init__(self) -> None:
        self.win: webview.Window | None = None
        self.headless = False  # janelas novas nascem sem aparecer
        self.maximized = False  # o pywebview não diz o estado da janela: vem dos eventos maximized/restored

    def attach(self, win: webview.Window) -> None:
        self.win = win
        win.events.maximized += lambda: setattr(self, "maximized", True)
        win.events.restored += lambda: setattr(self, "maximized", False)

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
            case "toggle_maximize":
                w.restore() if self.maximized else w.maximize()
            case "focus":  # shortcut: o pywebview não tem "trazer para a frente"; restore faz isso no Qt
                if not self.maximized:
                    w.restore()
            case "fullscreen":
                w.toggle_fullscreen()
            case "on_top" | "off_top":
                w.on_top = action == "on_top"

    def open_path(self, path: str, *, reveal: bool) -> None:
        _open_path(Path(path), reveal=reveal)

    def file_dialog(self, kind: str, options: dict[str, Any]) -> Any:
        if self.win is None:
            return None
        result = self.win.create_file_dialog(_DIALOGS[kind], **options)
        if not result:
            return None
        if kind == "open":
            return tuple(result)
        return result[0] if isinstance(result, (list, tuple)) else result

    def open_window(self, session: Session, name: str, options: dict[str, Any]) -> NativeTransport:
        """Outra janela no mesmo processo; nasce sem aparecer quando a app é headless (o Qt vale para todas)."""
        width, height = options["size"]
        transport = NativeTransport()
        transport.headless = self.headless
        win = webview.create_window(
            options["title"],
            STATIC.joinpath("index.html").as_uri(),
            **_out_of_sight(self.headless),
            text_select=True,
            width=width,
            height=height,
            frameless=options["frameless"],
            easy_drag=False,  # arrasta só pela TitleBar (.pywebview-drag-region), não pela janela toda
            background_color="#0a0a0a" if options["theme"] == "dark" else "#ffffff",
        )
        if win is None:
            raise RuntimeError(f"open_window({name!r}): o pywebview não criou a janela")
        win.expose(*bridge(session, name))
        transport.attach(win)
        _listen_drops(win, session, name)
        _ghost(win, transport.headless)
        _allow_remote(win)
        win.events.closed += lambda: session.window_closed(name)
        return transport

    def close(self) -> None:
        if self.win is not None:
            self.win.destroy()


def _open_path(path: Path, *, reveal: bool) -> None:
    """Abre `path` com o app padrão, ou a pasta que o contém (`reveal`). Nunca URL: só `file:` de caminho real."""
    # shortcut: `reveal` abre a pasta sem selecionar o arquivo; selecionar pede um comando por sistema
    # (explorer /select, open -R), que entra se alguém precisar
    if not webbrowser.open((path.parent if reveal else path).resolve().as_uri()):
        raise OSError(f"o sistema não abriu {path}")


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


class _RealDrops(list):
    """A lista de arrastos do pywebview, lembrando cada caminho que o sistema entregou.

    O pywebview só troca o `pywebviewFullPath` de um arquivo quando o nome casa com um arrasto de verdade; o
    que a página mandou nesse campo passa intacto. Um script na página poderia então forjar um `drop` com o
    caminho que quisesse. Só vale caminho que passou por aqui.
    """

    def __init__(self) -> None:
        super().__init__()
        self.seen: set[str] = set()

    def _note(self, files: Any) -> None:
        self.seen.update(unquote(path) for _name, path in files)

    def __iadd__(self, files: Any) -> _RealDrops:  # como as plataformas do pywebview acrescentam
        self._note(files)
        return super().__iadd__(files)

    def append(self, item: Any) -> None:
        self._note([item])
        super().append(item)


_drops = _RealDrops()
_dnd_state["paths"] = _drops


def drop_handler(session: Session, window: str = MAIN) -> Callable[[Any], None]:
    """Recebe o `drop` do DOM e entrega à sessão os caminhos reais (`pywebviewFullPath`, que o Qt preenche)."""

    def on_drop(event: Any) -> None:
        transfer = event.get("dataTransfer") if isinstance(event, dict) else None
        files = transfer.get("files") if isinstance(transfer, dict) else None
        sent = [f.get("pywebviewFullPath") for f in files or () if isinstance(f, dict)]
        paths = [p for p in sent if isinstance(p, str) and p in _drops.seen]  # forjado pela página fica de fora
        _drops.seen.difference_update(paths)
        node_id = _drop_target(event)
        if paths and node_id is not None:
            session.drop(node_id, paths, window)

    return on_drop


DROP_ATTACH_TRIES = 30  # de 0,1 s


def _listen_drops(win: webview.Window, session: Session, window: str = MAIN) -> None:
    """Liga o `drop` do documento à sessão; `prevent_default` impede a janela de navegar para o arquivo solto."""
    handler = DOMEventHandler(drop_handler(session, window), prevent_default=True)

    def attach() -> None:
        for _ in range(DROP_ATTACH_TRIES):
            try:
                win.dom.document.on("drop", handler)
                return
            except TypeError:  # no WebView2 o `loaded` chega antes de o JS responder: o pywebview recebe None
                time.sleep(0.1)
        print("ardor: não deu para ouvir arquivos soltos na janela", file=sys.stderr)

    win.events.loaded += attach


def _allow_remote(win: webview.Window) -> None:
    """Deixa a página (um arquivo local) carregar da rede (tiles do `Map`, imagem por URL) e copiar para a área
    de transferência. O Qt bloqueia os dois por padrão."""

    if not sys.platform.startswith("linux"):
        return  # WebView2 (Windows) e WKWebView (macOS) não são Qt e já deixam a página local carregar da rede

    def allow() -> None:  # roda na thread da GUI: o Qt não deixa tocar widgets de outra
        from qtpy.QtWebEngineCore import QWebEnginePage, QWebEngineSettings

        native: Any = win.native
        page = native.webview.page()
        attribute = QWebEngineSettings.WebAttribute
        page.settings().setAttribute(attribute.LocalContentCanAccessRemoteUrls, True)
        # ligar a rede na página zera o acesso a arquivo herdado do perfil: sem isto o vendor/ (leaflet.css) não carrega
        page.settings().setAttribute(attribute.LocalContentCanAccessFileUrls, True)

        def permit(url: Any, feature: Any) -> None:  # só copiar e colar passa; câmera, microfone e o resto, não
            # só a própria app (arquivo local): uma página de fora que entre na janela não lê a área de transferência
            wanted = feature == QWebEnginePage.Feature.ClipboardReadWrite and url.scheme() == "file"
            policy = QWebEnginePage.PermissionPolicy
            page.setFeaturePermission(
                url, feature, policy.PermissionGrantedByUser if wanted else policy.PermissionDeniedByUser
            )

        # o tratador do pywebview quebra com o PySide6 (passa int no lugar da política) e o pedido fica sem resposta
        page.featurePermissionRequested.disconnect()
        page.featurePermissionRequested.connect(permit)

    def schedule() -> None:
        from qtpy.QtCore import QTimer

        native: Any = win.native  # shortcut: só Qt (Linux); em outras GUIs falta o equivalente, quando precisar
        QTimer.singleShot(0, native, allow)

    win.events.loaded += schedule


QT_QUIET_RULE = "qt.qpa.wayland.textinput=false"  # avisa a cada foco no Wayland e não diz nada de útil


def quiet_qt_logs() -> None:
    """Cala o aviso do Qt a cada foco, somando à `QT_LOGGING_RULES` do usuário (a regra dele para a categoria vale)."""
    rules = os.environ.get("QT_LOGGING_RULES", "")
    if "qt.qpa.wayland.textinput" not in rules:
        os.environ["QT_LOGGING_RULES"] = ";".join(filter(None, (rules, QT_QUIET_RULE)))


def headless_env() -> None:
    """Prepara o Qt para rodar sem tela. Tem de vir antes de o webview iniciar; só faz algo no Linux."""
    if not sys.platform.startswith("linux"):
        return  # shortcut: sem tela só no Linux/Qt; no Windows/macOS a janela aparece, quando alguém precisar
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_QUICK_BACKEND"] = "software"  # só offscreen sai em branco: o WebEngine precisa dos dois e do flag
    flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
    if "--disable-gpu" not in flags.split():
        os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = f"{flags} --disable-gpu".strip()


OFF_SCREEN = -32000  # px; canto que nenhum monitor alcança


def _out_of_sight(headless: bool) -> dict[str, Any]:
    """Argumentos de `create_window` para a janela não aparecer. No Linux quem esconde é o Qt (`headless_env`).
    No Windows ela vai para fora da tela: escondido, o WebView2 para de desenhar e a foto sai em branco.
    No macOS nasce escondida e `_ghost` a põe na tela transparente."""
    if not headless or sys.platform.startswith("linux"):
        return {}
    if sys.platform == "win32":
        return {"x": OFF_SCREEN, "y": OFF_SCREEN}
    return {"hidden": True}


def _ghost(win: webview.Window, headless: bool) -> None:
    """macOS: a janela headless entra na tela com opacidade zero e sem receber o mouse. Só escondida, o WKWebView
    segura animações e `requestAnimationFrame`; posta fora da tela pelo pywebview, a janela nem abre."""
    if not headless or sys.platform != "darwin":
        return

    def show() -> None:
        from PyObjCTools import AppHelper  # ty: ignore[import-not-found]

        native: Any = win.native

        def appear() -> None:
            native.setAlphaValue_(0.0)
            native.setIgnoresMouseEvents_(True)
            native.orderFrontRegardless()

        AppHelper.callAfter(appear)

    win.events.before_load += show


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
    quiet_qt_logs()
    if headless or screenshot:
        headless_env()
    transport = NativeTransport()
    transport.headless = bool(headless or screenshot)
    session = Session(app, transport)
    if app.dev:
        reload.watch(session)
    menus: tuple[Menu, ...] = app.menu
    win = webview.create_window(
        app.title,
        STATIC.joinpath("index.html").as_uri(),
        **_out_of_sight(transport.headless),
        text_select=True,
        width=app.size[0],
        height=app.size[1],
        min_size=app.size if screenshot else app.min_size,  # a foto tem de sair do tamanho pedido
        menu=_menu(menus, session) if menus else [],
        background_color="#0a0a0a" if app.theme == "dark" else "#ffffff",
        confirm_close=app.confirm_close,
        frameless=app.frameless,
        easy_drag=False,  # arrasta só pela TitleBar (.pywebview-drag-region), não pela janela toda
    )
    if win is not None:
        win.expose(*bridge(session))
        transport.attach(win)
        _listen_drops(win, session)
        _ghost(win, transport.headless)
        _allow_remote(win)
        win.events.closing += session.close  # on_close roda com a janela ainda aberta; devolver False cancela o fechar
        win.events.closed += session.close_windows  # fechar a principal fecha as outras
    gui = "qt" if sys.platform.startswith("linux") else None
    if smoke is not None:
        driver = partial(_smoke, seconds=smoke)
    if screenshot is not None:
        driver = partial(_screenshot, path=Path(screenshot))
    if driver is None:
        # DevTools abre uma porta de depuração remota em localhost: só com pedido explícito, não com todo --dev
        webview.start(gui=gui, debug=app.dev and os.environ.get("ARDOR_DEVTOOLS") == "1")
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
    grab = _grab_qt if sys.platform.startswith("linux") else _grab_winforms if sys.platform == "win32" else _grab_cocoa
    try:
        ok = grab(win, path)
    except Exception as exc:  # a foto é diagnóstico: o erro vai para a saída, e a janela fecha do mesmo jeito
        print(f"ardor: screenshot falhou: {exc!r}", file=sys.stderr)
        ok = False
    print(json.dumps({"mode": "native", "screenshot": str(path), "ok": ok}))
    transport.close()


GRAB_TIMEOUT = 10  # segundos esperando a GUI entregar a imagem


def _grab_qt(win: Any, path: Path) -> bool:
    from qtpy.QtCore import QTimer

    saved: list[bool] = []
    done = threading.Event()

    def grab() -> None:  # roda na thread da GUI: o Qt não deixa tocar widgets de outra
        saved.append(win.native.webview.grab().save(str(path)))
        done.set()

    QTimer.singleShot(0, win.native, grab)
    done.wait(GRAB_TIMEOUT)
    return bool(saved and saved[0])


def _grab_winforms(win: Any, path: Path) -> bool:
    """WebView2: `CapturePreviewAsync` grava o PNG num stream; a chamada tem de sair da thread da janela."""
    from Microsoft.Web.WebView2.Core import CoreWebView2CapturePreviewImageFormat  # ty: ignore[import-not-found]
    from System import Action  # ty: ignore[import-not-found]
    from System.IO import FileMode, FileStream  # ty: ignore[import-not-found]

    form = win.native
    stream = FileStream(str(path), FileMode.Create)
    tasks: list[Any] = []

    def start() -> None:
        tasks.append(form.webview.CoreWebView2.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png, stream))

    try:
        form.Invoke(Action(start))
        deadline = time.monotonic() + GRAB_TIMEOUT
        while not tasks[0].IsCompleted and time.monotonic() < deadline:
            time.sleep(0.05)
        return bool(tasks[0].IsCompleted and not tasks[0].IsFaulted)
    finally:
        stream.Close()


def _grab_cocoa(win: Any, path: Path) -> bool:
    """WKWebView: `takeSnapshot` devolve um NSImage num retorno de chamada, na thread principal."""
    import AppKit  # ty: ignore[import-not-found]
    from PyObjCTools import AppHelper  # ty: ignore[import-not-found]
    from webview.platforms.cocoa import BrowserView

    view = BrowserView.instances[win.uid].webview
    saved: list[bool] = []
    done = threading.Event()

    def handler(image: Any, error: Any) -> None:
        if image is not None:
            bitmap = AppKit.NSBitmapImageRep.imageRepWithData_(image.TIFFRepresentation())
            data = bitmap.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, None)
            saved.append(bool(data.writeToFile_atomically_(str(path), True)))
        done.set()

    AppHelper.callAfter(view.takeSnapshotWithConfiguration_completionHandler_, None, handler)
    done.wait(GRAB_TIMEOUT)
    return bool(saved and saved[0])


def _mounted(win: Any) -> bool:
    try:
        return int(win.evaluate_js("document.querySelectorAll('[data-id]').length") or 0) > 1
    except Exception:  # a página ainda está carregando
        return False
