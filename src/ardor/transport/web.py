"""Browser mode: the same app in a browser, served on 127.0.0.1. Stdlib only.

Python → JS over SSE (`GET /api/stream`); JS → Python over POST (`/api/ready`, `/api/event`, `/api/rows`).
A random token per run goes in the URL fragment (`#token=...`) and comes back in the `X-Ardor-Token` header;
only the SSE puts the token in the query, because EventSource cannot send headers. One tab at a time: opening
another rebuilds the screen in it.

shortcut: one user per process and no login; serving other people needs per-tab state and
authentication (planned, see "Future plans" in the README).
"""

from __future__ import annotations

import atexit
import hmac
import json
import mimetypes
import os
import queue
import re
import secrets
import shutil
import signal
import tempfile
import threading
import time
import webbrowser
from collections.abc import Callable, Generator
from contextlib import contextmanager
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer
from typing import TYPE_CHECKING, Any
from urllib.parse import parse_qs, quote, urlencode, urlparse

from .. import desktop, media, reload, vendor
from ..session import Session
from ..store import WINDOWS_DEVICE
from ..uploads import UploadError, Uploads

if TYPE_CHECKING:
    from ..app import App
    from ..state import State

STATIC = Path(__file__).resolve().parent.parent / "static"
AUTH_HEADER = "X-Ardor-Token"  # the header that carries the run token
SOCKET_TIMEOUT = 30  # seconds without data in a request; a stalled connection does not hold the thread forever
MAX_BODY = 1_000_000  # bytes in a POST; an event is small
MAX_ROWS = 500
MAX_DOWNLOAD = 100 * 1024 * 1024  # bytes of a `save_file` the browser may download
DOWNLOAD_TTL = 300  # seconds a written save waits for the browser; after that it is dropped
MAX_NAME = 120  # characters of a downloaded file name
MAX_SUFFIX = 16  # of those, the most the extension may take
KEEPALIVE_S = 15


MEDIA_CHUNK = 64 * 1024  # bytes read at a time from a media file
_RANGE = re.compile(r"bytes=(\d*)-(\d*)")


def _byte_range(header: str | None, size: int) -> tuple[int, int] | None:
    """`(start, length)` for a `Range` header over `size` bytes: the whole file with no header, `None` if unmet."""
    if not header:
        return 0, size
    match = _RANGE.fullmatch(header.strip())  # one range only: what a media player sends
    if not match or not (match[1] or match[2]):
        return None
    if not match[1]:  # `-n`: the last n bytes
        start = max(0, size - int(match[2]))
        return (start, size - start) if int(match[2]) and size else None
    start = int(match[1])
    end = min(int(match[2]), size - 1) if match[2] else size - 1
    return (start, end - start + 1) if start <= end else None


# controls (C0, C1), bidi marks and embeddings (they flip `exe.txt` into `txt.exe`), and what a path or header refuses
_UNSAFE_NAME = re.compile(r'[\x00-\x1f\x7f-\x9f"\\/:*?<>|;\u200e\u200f\u202a-\u202e\u2066-\u2069]')


def _file_name(name: str) -> str:
    """A name safe for a path and a header: no folders, controls or quotes, never empty, never a Windows device.
    Too long, the stem is cut and the extension stays."""
    base = _UNSAFE_NAME.sub("_", Path(name.replace("\\", "/")).name).strip(". ")
    stem, suffix = os.path.splitext(base)
    suffix = suffix[:MAX_SUFFIX]
    stem = stem[: MAX_NAME - len(suffix)].rstrip(". ") or "download"
    return f"_{stem}{suffix}" if WINDOWS_DEVICE.fullmatch(stem) else f"{stem}{suffix}"


class WebTransport:
    native = False  # the browser has its own frame: without `frameless`, the TitleBar shows only the title

    def __init__(self, token: str | None = None) -> None:
        self.outbox: queue.Queue[dict[str, Any] | None] = queue.Queue()
        self.server: ThreadingHTTPServer | None = None
        self.uploads = Uploads()  # the files `read=True` components receive; removed when the run ends
        self.saves: Path | None = None  # private folder of the `save_file` files (made on the first one)
        self.downloads: dict[str, tuple[Path, str, float]] = {}  # one-time id -> (file, name, time) of a written save
        self._saves_lock = threading.Lock()  # the dialog workers and the HTTP threads share `saves` and `downloads`
        self.token = token or secrets.token_urlsafe(
            24
        )  # `media_url` puts it in the URL: a media tag cannot send headers

    def send(self, message: dict[str, Any]) -> None:
        if message.get("op") == "mount":
            message = {**message, "vendor": vendor.urls(lambda lib, _: f"vendor/{lib}")}
        self.outbox.put(message)

    def window(self, action: str, arg: Any) -> None:
        if action == "set_title":
            self.send({"op": "patch", "patches": [["title", str(arg)]]})

    def file_dialog(self, kind: str, options: dict[str, Any]) -> Any:
        """`save`: a path in a private folder for the app to write; `dialog_done` then sends it as a download."""
        if kind != "save":
            raise NotImplementedError("open and folder dialogs only exist in native mode")
        with self._saves_lock:
            if self.saves is None:
                self.saves = Path(tempfile.mkdtemp(prefix="ardor-save-"))  # mode 0700
                atexit.register(self.discard)  # the interpreter ends without `run_web`'s `finally` (exit, SIGHUP)
            folder = Path(tempfile.mkdtemp(dir=self.saves))
        return str(folder / _file_name(str(options.get("save_filename") or "")))

    def dialog_done(self, session: Session, kind: str, path: str, ok: bool = True) -> None:
        """The save handler ended (`ok`: without raising): the file it wrote goes to the browser once (the token is
        still needed). A save nobody downloaded within `DOWNLOAD_TTL` is dropped."""
        if kind != "save":
            return
        file = Path(path)
        size = file.stat().st_size if ok and file.is_file() else None
        if size is None or size > MAX_DOWNLOAD:  # not written, or the handler failed (its error was already shown)
            shutil.rmtree(file.parent, ignore_errors=True)
            if size is not None:
                session.submit(session._report, ValueError(f"save_file: over {MAX_DOWNLOAD // 2**20} MiB"))
            return
        key, now = secrets.token_urlsafe(16), time.monotonic()
        with self._saves_lock:
            for old in [k for k, (_, _, born) in self.downloads.items() if now - born > DOWNLOAD_TTL]:
                shutil.rmtree(self.downloads.pop(old)[0].parent, ignore_errors=True)
            self.downloads[key] = file, file.name, now
        self.send({"op": "patch", "patches": [["download", f"/download/{key}?{urlencode({'token': self.token})}"]]})

    def discard(self) -> None:
        """Removes the saves nobody downloaded."""
        with self._saves_lock:
            saves, self.saves = self.saves, None
            self.downloads.clear()
        if saves is not None:
            shutil.rmtree(saves, ignore_errors=True)
            atexit.unregister(self.discard)

    def media_url(self, path: Path) -> str:
        return f"/media?{urlencode({'key': self.media_key(str(path)), 'path': str(path)})}"

    def media_key(self, path: str) -> str:
        """Opens this one file: an address that leaves the page (a link, a history) does not carry the run token."""
        return hmac.digest(self.token.encode(), path.encode(), "sha256").hex()

    def open_path(self, path: str, *, reveal: bool) -> None:
        """In the browser the server opens nothing on the machine of whoever is viewing the page."""

    def export_page(self, path: str) -> None:
        # shortcut: the server cannot rasterise the browser's page; `window.print()` would make a PDF, not this PNG
        raise NotImplementedError("export_page is native-only; with --web use the browser's own print or save")

    def open_url(self, url: str) -> None:
        self.send({"op": "patch", "patches": [["open_url", url]]})

    def notify(self, session: Session, note: desktop.Notice, on_click: Callable[..., Any] | None) -> None:
        desktop.page_notice(session, note, on_click)  # the browser's Notification API, a toast if it refuses

    def dismiss_notice(self, session: Session, key: str) -> None:
        desktop.page_dismiss(session, key)

    def set_tray(self, session: Session, tray: desktop.Tray, items: tuple[desktop.TrayEntry, ...]) -> None:
        desktop.tray_unavailable(session, desktop.TRAY_WEB)

    def open_window(self, session: Session, name: str, options: dict[str, Any]) -> WebTransport:
        # shortcut: --web serves one tab; another window would need a Session per tab (see "Future plans")
        raise NotImplementedError(f"open_window({name!r}) is native-only; --web has a single window")

    def close(self) -> None:
        self.outbox.put(None)
        if self.server is not None:
            threading.Thread(target=self.server.shutdown, daemon=True).start()


def _handler(session: Session, transport: WebTransport, token: str) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = "ardor"
        timeout = SOCKET_TIMEOUT

        def log_message(self, format: str, *args: Any) -> None:
            return  # no per-request log: the token would show up in the SSE URLs

        def _authorized(self) -> bool:
            sent = self.headers.get(AUTH_HEADER) or parse_qs(urlparse(self.path).query).get("token", [""])[0]
            return sent.isascii() and hmac.compare_digest(sent, token)  # compare_digest raises on non-ASCII

        def _json(self, status: int, body: Any) -> None:
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _local(self) -> bool:
            """Did the request come to this address? Another name pointing at 127.0.0.1 is DNS rebinding."""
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
            if path == "/media":
                self._media()
                return
            if path.startswith("/download/"):
                self._download(path.removeprefix("/download/"))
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
                self._json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "too large"})
                return
            raw = self.rfile.read(length)
            url = urlparse(self.path)
            if url.path.startswith("/api/upload/"):
                self._upload(url.path.removeprefix("/api/upload/"), parse_qs(url.query), raw)
                return
            try:
                body = json.loads(raw or b"{}")
            except ValueError:
                self._json(HTTPStatus.BAD_REQUEST, {"error": "json"})
                return
            self._json(HTTPStatus.OK, self._api(url.path, body))

        def _upload(self, step: str, query: dict[str, list[str]], raw: bytes) -> None:
            """`read=True` on a file component: the page sends the file in steps (see `uploads.py`)."""
            try:
                self._json(HTTPStatus.OK, transport.uploads.handle(step, query, raw, session))
            except UploadError as exc:
                self._json(exc.status, {"error": str(exc)})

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
            # each tab has its own queue: the old connection must not take (and lose) the new tab's mount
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
                    return  # the tab closed; the next one mounts from scratch with /api/ready

        def _media(self) -> None:
            """A file of `App(media=...)`, for `<audio>`, `<video>` and `<img>`; it needs the key of its address."""
            query = parse_qs(urlparse(self.path).query)
            path, key = (query.get(name, [""])[0] for name in ("path", "key"))
            if not (key.isascii() and hmac.compare_digest(key, transport.media_key(path))):
                self._json(HTTPStatus.FORBIDDEN, {"error": "key"})
                return
            try:
                file = media.resolve(path, session.app.media)
                size = file.stat().st_size
                source = file.open("rb")
            except ValueError, OSError:
                self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})
                return
            with source:
                span = _byte_range(self.headers.get("Range"), size)
                if span is None:
                    self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.end_headers()
                    return
                start, length = span
                partial = length != size
                self.send_response(HTTPStatus.PARTIAL_CONTENT if partial else HTTPStatus.OK)
                if partial:
                    self.send_header("Content-Range", f"bytes {start}-{start + length - 1}/{size}")
                self.send_header("Accept-Ranges", "bytes")  # the player seeks with Range
                self.send_header("Content-Type", _content_type(file.name))
                self.send_header("Content-Length", str(length))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Security-Policy", "sandbox")  # an .html in the folder does not run as the app
                self.end_headers()
                try:
                    source.seek(start)
                    while length > 0 and (chunk := source.read(min(length, MEDIA_CHUNK))):
                        self.wfile.write(chunk)
                        length -= len(chunk)
                except OSError:
                    return  # the player closed the connection (seek, pause)

        def _download(self, key: str) -> None:
            """A `save_file` the app wrote, once: needs the token, and the id comes from `dialog_done` only."""
            if not self._authorized():
                self._json(HTTPStatus.FORBIDDEN, {"error": "token"})
                return
            with transport._saves_lock:
                found = transport.downloads.pop(key, None)
            if found is None:
                self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})
                return
            file, name, _ = found
            try:
                self._send_file(file, name)
            finally:
                shutil.rmtree(file.parent, ignore_errors=True)

        def _send_file(self, file: Path, name: str) -> None:
            """Streams the file in chunks and never more than `MAX_DOWNLOAD` bytes, whatever the file grows to."""
            try:
                source = file.open("rb")
            except OSError:
                self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})
                return
            with source:
                size = os.fstat(source.fileno()).st_size
                if size > MAX_DOWNLOAD:
                    self._json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "too large"})
                    return
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(name)}")
                self.send_header("Content-Length", str(size))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                try:
                    while size > 0 and (chunk := source.read(min(size, MEDIA_CHUNK))):
                        self.wfile.write(chunk)
                        size -= len(chunk)
                except OSError:
                    return  # the browser gave up

        def _static(self, path: str) -> None:
            root, name = STATIC, "index.html" if path in {"", "/"} else path.lstrip("/")
            if name.startswith("vendor/"):  # /vendor/<lib>/...: only inside the installed extra's folder
                lib, _, name = name.removeprefix("vendor/").partition("/")
                root = vendor.path(lib) if lib in vendor.LIBS else None
            file = (root / name).resolve() if root else None
            if root is None or file is None or not file.is_relative_to(root) or not file.is_file():
                self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})
                return
            data = file.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", _content_type(file.name))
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
        """Skip `HTTPServer`'s `socket.getfqdn`: on macOS the reverse lookup of 127.0.0.1 delays startup by seconds."""
        TCPServer.server_bind(self)
        self.server_name, self.server_port = str(self.server_address[0]), self.server_address[1]


# the Windows registry may call scripts text/plain, and a browser refuses to run a module served like that
SCRIPT_TYPES = {".js": "text/javascript", ".mjs": "text/javascript"}


def _content_type(name: str) -> str:
    return SCRIPT_TYPES.get(Path(name).suffix.lower()) or mimetypes.guess_type(name)[0] or "application/octet-stream"


def _stop_on_signals() -> dict[signal.Signals, Any]:
    """SIGTERM and SIGHUP end the run like Ctrl+C, so `run_web`'s `finally` removes the temp files. Only from the
    main thread and only where nobody installed a handler; returns what to put back."""
    if threading.current_thread() is not threading.main_thread():
        return {}

    def stop(_signum: int, _frame: Any) -> None:
        raise KeyboardInterrupt

    previous: dict[signal.Signals, Any] = {}
    for name in ("SIGTERM", "SIGHUP"):  # no SIGHUP on Windows
        if (sig := getattr(signal, name, None)) is not None and signal.getsignal(sig) is signal.SIG_DFL:
            previous[sig] = signal.signal(sig, stop)
    return previous


@contextmanager
def serving[T: WebTransport](
    app: App[Any], transport_type: type[T], *, port: int = 0
) -> Generator[tuple[Session, T, _Server, str]]:
    """The session, its transport, its server (bound to 127.0.0.1, not answering yet) and the address with the token."""
    token = secrets.token_urlsafe(24)
    transport = transport_type(token)
    session = Session(app, transport)
    if app.dev:
        reload.watch(session)
    server = _Server(("127.0.0.1", port), _handler(session, transport, token))
    transport.server = server
    try:
        yield session, transport, server, f"http://127.0.0.1:{server.server_address[1]}/#token={token}"
    finally:
        server.server_close()
        session.stop()
        transport.uploads.close()
        transport.discard()
        time.sleep(0.05)


def run_web(app: App[Any], *, port: int = 0, smoke: float | None = None, headless: bool = False) -> State:
    # tests, CI and --headless do not open the browser
    open_browser = not (headless or os.environ.get("ARDOR_NO_BROWSER"))
    with serving(app, WebTransport, port=port) as (session, transport, server, url):
        print(f"ardor: {app.title} at {url}", flush=True)
        if smoke is not None:
            threading.Timer(smoke, transport.close).start()
        elif open_browser:
            threading.Timer(0.3, webbrowser.open, (url,)).start()
        previous = _stop_on_signals()
        try:
            server.serve_forever(poll_interval=0.2)
        except KeyboardInterrupt:
            pass
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)
    return session.state
