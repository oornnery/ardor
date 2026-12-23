"""JSON-RPC to a child process over its stdin and stdout, framed with `Content-Length` (the LSP base protocol).

The process starts with `subprocess.Popen` and an argv list (no shell). A reader thread parses the server's messages:
answers wake the request that waits for them, notifications go to `handle`. A frame that is too big or not JSON is
dropped and reading goes on; when the process ends, every waiting request gets `None`.
"""

from __future__ import annotations

import json
import logging
import shutil
import subprocess  # nosec B404
import sys
import threading
from collections.abc import Callable, Sequence
from contextlib import suppress
from itertools import count
from typing import IO, Any

log = logging.getLogger("ardor")

MESSAGE_MAX = 8_000_000  # bytes of one message from the server; a bigger one is skipped
HEADER_MAX = 4_096  # bytes of one header line
SKIP_CHUNK = 65_536
EXIT_WAIT_S = 0.5  # how long `close` waits for the process to leave on its own before killing it
_EOF = object()

type Done = Callable[[Any], None]


def read_frame(stream: IO[bytes]) -> Any:
    """The next message (a dict), `None` for a frame that was dropped, `_EOF` at the end of the stream."""
    length = None
    while True:
        line = stream.readline(HEADER_MAX)
        if not line:
            return _EOF
        if not line.strip():
            break
        name, _, value = line.partition(b":")
        if name.strip().lower() == b"content-length":
            with suppress(ValueError):
                length = int(value.strip())
    if length is None or length < 0:
        log.warning("language server: a frame without Content-Length was dropped")
        return None
    if length > MESSAGE_MAX:
        log.warning("language server: a message of %d bytes was dropped (limit %d)", length, MESSAGE_MAX)
        while length > 0:
            chunk = stream.read(min(length, SKIP_CHUNK))
            if not chunk:
                return _EOF
            length -= len(chunk)
        return None
    body = stream.read(length)
    if len(body) < length:
        return _EOF
    try:
        message = json.loads(body)
    except ValueError:  # bad JSON or bad UTF-8
        log.warning("language server: a message that is not JSON was dropped")
        return None
    return message if isinstance(message, dict) else None


def _message(method: str, params: Any, req_id: int | None = None) -> dict[str, Any]:
    """A request (with `req_id`) or a notification; no `params` key for `None` (`shutdown`, `exit`)."""
    message: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
    if req_id is not None:
        message["id"] = req_id
    if params is not None:
        message["params"] = params
    return message


class Rpc:
    """One server process: `start`, `call`/`request`/`notify`, `close`. `handle(method, params)` gets the server's
    notifications on the reader thread, `ended()` runs there after the process left."""

    def __init__(self, argv: Sequence[str], handle: Callable[[str, Any], None], ended: Callable[[], None]) -> None:
        self.argv = list(argv)
        self.handle = handle
        self.ended = ended
        self.proc: subprocess.Popen[bytes] | None = None
        self.alive = False
        self._ids = count(1)
        self._pending: dict[int, Done] = {}
        self._lock = threading.Lock()  # `_pending`
        self._write = threading.Lock()  # one frame at a time, and `_fd`

    def start(self) -> None:
        """Start the process and the reader; `OSError` when it cannot start (missing binary...)."""
        # `which` finds `pyright-langserver.cmd` on Windows; the argv comes from the app's code, never from the page
        argv = [shutil.which(self.argv[0]) or self.argv[0], *self.argv[1:]]
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        self.proc = subprocess.Popen(  # noqa: S603  the app's own argv, no shell  # nosec B603
            argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=flags
        )
        self.alive = True
        threading.Thread(target=self._read, args=(self.proc.stdout,), name="ardor-lsp-reader", daemon=True).start()

    def call(self, method: str, params: Any, done: Done) -> bool:
        """Send a request; `done(result)` runs on the reader thread (`None` for an error or a dead server)."""
        req_id = next(self._ids)
        with self._lock:
            self._pending[req_id] = done
        if self._send(_message(method, params, req_id)):
            return True
        with self._lock:
            self._pending.pop(req_id, None)
        return False

    def request(self, method: str, params: Any, timeout: float) -> Any:
        """Send a request and wait for the result; `None` after `timeout` seconds, on an error or a dead server."""
        box: list[Any] = []
        arrived = threading.Event()

        def done(result: Any) -> None:
            box.append(result)
            arrived.set()

        if not self.call(method, params, done) or not arrived.wait(timeout):
            return None  # a late answer finds `box` unread and is dropped
        return box[0]

    def notify(self, method: str, params: Any = None) -> None:
        self._send(_message(method, params))

    def close(self, *, graceful: bool) -> None:
        """`shutdown` and `exit` when `graceful`, then the process is killed if it has not left in `EXIT_WAIT_S`."""
        proc = self.proc
        if proc is None:
            return
        if graceful and self.alive:
            self.request("shutdown", None, EXIT_WAIT_S)
            self.notify("exit")
        with self._write, suppress(OSError):  # a server that left may refuse the flush
            if proc.stdin:
                proc.stdin.close()
        try:
            proc.wait(EXIT_WAIT_S)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        self.proc, self.alive = None, False

    # ------------------------------------------------------------ inside

    def _send(self, message: dict[str, Any]) -> bool:
        body = json.dumps(message, ensure_ascii=False).encode()
        data = b"Content-Length: %d\r\n\r\n%b" % (len(body), body)
        with self._write:
            if self.proc is None or self.proc.stdin is None or self.proc.stdin.closed or not self.alive:
                return False
            try:
                self.proc.stdin.write(data)
                self.proc.stdin.flush()
            except OSError as exc:  # the server left: the reader reports it
                log.warning("language server %s: write failed: %s", self.argv[0], exc)
                self.alive = False
                return False
        return True

    def _read(self, stream: IO[bytes]) -> None:
        try:
            while (message := read_frame(stream)) is not _EOF:
                if message is not None:
                    self._dispatch(message)
        except (OSError, ValueError) as exc:
            log.warning("language server %s: read failed: %s", self.argv[0], exc)
        finally:
            stream.close()
            if self.proc and self.proc.stdin and not self.proc.stdin.closed:  # not closed by us
                log.warning("language server %s stopped", self.argv[0])
            self.alive = False
            with self._lock:
                waiting, self._pending = list(self._pending.values()), {}
            for done in waiting:
                done(None)
            self.ended()

    def _dispatch(self, message: dict[str, Any]) -> None:
        method = message.get("method")
        if isinstance(method, str) and "id" in message:  # a request of the server: answer so it does not wait
            params = message.get("params")
            items = params.get("items") if isinstance(params, dict) else None
            result = [None] * len(items) if method == "workspace/configuration" and isinstance(items, list) else None
            self._send({"jsonrpc": "2.0", "id": message["id"], "result": result})
        elif isinstance(method, str):
            try:
                self.handle(method, message.get("params"))
            except Exception:  # a bad notification must not end the reader
                log.exception("language server %s: %s failed", self.argv[0], method)
        elif "id" in message:
            with self._lock:
                done = self._pending.pop(message["id"], None) if isinstance(message["id"], int) else None
            if done is not None:
                done(None if "error" in message else message.get("result"))
