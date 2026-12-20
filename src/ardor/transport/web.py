"""Modo navegador: a mesma app num navegador, servida em 127.0.0.1. Só stdlib.

Python → JS por SSE (`GET /api/stream`); JS → Python por POST (`/api/ready`, `/api/event`, `/api/rows`).
Um token aleatório por execução vai no fragmento da URL (`#token=...`) e volta no cabeçalho `X-Ardor-Token`;
só o SSE leva o token na query, porque o EventSource não manda cabeçalhos. Uma aba por vez: abrir outra
remonta a tela nela.

shortcut: um usuário por processo e sem login; para servir a outras pessoas faltam estado por aba e
autenticação (planejado para o futuro, ver "Planos para o futuro" no README).
"""

from __future__ import annotations

import hmac
import json
import mimetypes
import os
import queue
import secrets
import threading
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer
from typing import TYPE_CHECKING, Any
from urllib.parse import parse_qs, urlparse

from .. import reload, vendor
from ..session import Session

if TYPE_CHECKING:
    from ..app import App
    from ..state import State

STATIC = Path(__file__).resolve().parent.parent / "static"
TOKEN_HEADER = "X-Ardor-Token"  # noqa: S105  nome do cabeçalho, não um segredo  # nosec B105
SOCKET_TIMEOUT = 30  # segundos sem dados num pedido; conexão parada não prende a thread para sempre
MAX_BODY = 1_000_000  # bytes num POST; um evento é pequeno
MAX_ROWS = 500
KEEPALIVE_S = 15


class WebTransport:
    native = False  # o navegador tem a moldura dele: sem `frameless`, a TitleBar fica só com o título

    def __init__(self) -> None:
        self.outbox: queue.Queue[dict[str, Any] | None] = queue.Queue()
        self.server: ThreadingHTTPServer | None = None

    def send(self, message: dict[str, Any]) -> None:
        if message.get("op") == "mount":
            message = {**message, "vendor": vendor.urls(lambda lib, _: f"vendor/{lib}")}
        self.outbox.put(message)

    def window(self, action: str, arg: Any) -> None:
        if action == "set_title":
            self.send({"op": "patch", "patches": [["title", str(arg)]]})

    def file_dialog(self, kind: str, options: dict[str, Any]) -> Any:
        raise NotImplementedError("diálogos de arquivo só existem no modo nativo")

    def open_path(self, path: str, *, reveal: bool) -> None:
        """No navegador o servidor não abre nada na máquina de quem olha a página."""

    def open_window(self, session: Session, name: str, options: dict[str, Any]) -> WebTransport:
        # shortcut: o --web atende uma aba só; outra janela pediria uma Session por aba (ver "Planos para o futuro")
        raise NotImplementedError(f"open_window({name!r}) só no app nativo; no --web há uma janela só")

    def close(self) -> None:
        self.outbox.put(None)
        if self.server is not None:
            threading.Thread(target=self.server.shutdown, daemon=True).start()


def _handler(session: Session, transport: WebTransport, token: str) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = "ardor"
        timeout = SOCKET_TIMEOUT

        def log_message(self, format: str, *args: Any) -> None:
            return  # sem log por pedido: o token apareceria nas URLs do SSE

        def _authorized(self) -> bool:
            sent = self.headers.get(TOKEN_HEADER) or parse_qs(urlparse(self.path).query).get("token", [""])[0]
            return sent.isascii() and hmac.compare_digest(sent, token)  # compare_digest levanta com não ASCII

        def _json(self, status: int, body: Any) -> None:
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _local(self) -> bool:
            """O pedido veio para este endereço? Outro nome apontando para 127.0.0.1 é DNS rebinding."""
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            if host in ("127.0.0.1", "localhost"):
                return True
            self._json(HTTPStatus.FORBIDDEN, {"error": "host"})
            return False

        def do_GET(self) -> None:
            if not self._local():
                return
            path = urlparse(self.path).path
            if path == "/api/stream":
                if not self._authorized():
                    self._json(HTTPStatus.FORBIDDEN, {"error": "token"})
                    return
                self._stream()
                return
            self._static(path)

        def do_POST(self) -> None:
            if not self._local():
                return
            if not self._authorized():
                self._json(HTTPStatus.FORBIDDEN, {"error": "token"})
                return
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= MAX_BODY:
                self._json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "grande demais"})
                return
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except ValueError:
                self._json(HTTPStatus.BAD_REQUEST, {"error": "json"})
                return
            self._json(HTTPStatus.OK, self._api(urlparse(self.path).path, body))

        def _api(self, path: str, body: dict[str, Any]) -> Any:
            if path == "/api/ready":
                session.ready()
            elif path == "/api/event" and isinstance(body.get("name"), str):
                if isinstance(body.get("id"), (int, str)):
                    session.event(body["id"], body["name"], body.get("data"))
            elif path == "/api/rows":
                start, end, node = body.get("start"), body.get("end"), body.get("id")
                ints = isinstance(start, int) and isinstance(end, int) and isinstance(node, int)
                if ints and 0 <= end - start <= MAX_ROWS:
                    return session.rows(node, start, end)
                return {"rows": [], "count": 0}
            return {"ok": True}

        def _stream(self) -> None:
            # cada aba tem a sua fila: a conexão antiga não pode pegar (e perder) a montagem da aba nova
            mine: queue.Queue[dict[str, Any] | None] = queue.Queue()
            old, transport.outbox = transport.outbox, mine
            old.put(None)
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            while True:
                try:
                    message = mine.get(timeout=KEEPALIVE_S)
                except queue.Empty:
                    message = {"op": "ping"}
                if message is None:
                    return
                try:
                    self.wfile.write(f"data: {json.dumps(message)}\n\n".encode())
                    self.wfile.flush()
                except OSError:
                    return  # a aba fechou; a próxima monta do zero com /api/ready

        def _static(self, path: str) -> None:
            root, name = STATIC, "index.html" if path in {"", "/"} else path.lstrip("/")
            if name.startswith("vendor/"):  # /vendor/<lib>/...: só dentro da pasta do extra instalado
                lib, _, name = name.removeprefix("vendor/").partition("/")
                root = vendor.path(lib) if lib in vendor.LIBS else None
            file = (root / name).resolve() if root else None
            if root is None or file is None or not file.is_relative_to(root) or not file.is_file():
                self._json(HTTPStatus.NOT_FOUND, {"error": "não encontrado"})
                return
            data = file.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", mimetypes.guess_type(file.name)[0] or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(data)

    return Handler


class _Server(ThreadingHTTPServer):
    daemon_threads = True

    def server_bind(self) -> None:
        """Sem o `socket.getfqdn` do `HTTPServer`: no macOS a busca reversa de 127.0.0.1 atrasa a subida em segundos."""
        TCPServer.server_bind(self)
        self.server_name, self.server_port = str(self.server_address[0]), self.server_address[1]


def run_web(app: App[Any], *, port: int = 0, smoke: float | None = None, headless: bool = False) -> State:
    # testes, CI e --headless não abrem o navegador
    open_browser = not (headless or os.environ.get("ARDOR_NO_BROWSER"))
    token = secrets.token_urlsafe(24)
    transport = WebTransport()
    session = Session(app, transport)
    if app.dev:
        reload.watch(session)
    server = _Server(("127.0.0.1", port), _handler(session, transport, token))
    transport.server = server
    url = f"http://127.0.0.1:{server.server_address[1]}/#token={token}"
    print(f"ardor: {app.title} em {url}", flush=True)
    if smoke is not None:
        threading.Timer(smoke, transport.close).start()
    elif open_browser:
        threading.Timer(0.3, webbrowser.open, (url,)).start()
    try:
        server.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        session.stop()
        time.sleep(0.05)
    return session.state
