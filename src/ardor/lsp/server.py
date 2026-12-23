"""`LanguageServer`: a language server (pyright, ruff, rust-analyzer...) behind the `CodeEditor` hooks."""

from __future__ import annotations

import atexit
import os
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..components.code_editor import CodeCompletion, CodeLocation, CodePosition, resolve_language
from ..effects.effects import _sink
from ..tree import bind
from . import convert
from .rpc import Rpc, log

if TYPE_CHECKING:
    from ..app import App

REQUEST_S = 1.0  # under the 1.5 s the page waits for a hook
Write = Callable[[Any, Any], None]  # (state, diagnostics): a field setter or a handler
LANGUAGE_IDS = {  # the rest has the same name in LSP
    "jsx": "javascriptreact",
    "tsx": "typescriptreact",
    "shell": "shellscript",
    "protobuf": "proto",
}


@dataclass(slots=True)
class _Doc:
    path: str
    version: int
    text: str
    setter: Write | None


class LanguageServer:
    """A language server over stdio for `CodeEditor`: completion, hover, go to definition and diagnostics.

        LSP = LanguageServer(["pyright-langserver", "--stdio"], root=project)
        app = App(Doc(), view)
        LSP.app = app  # diagnostics reach the state through `app.post`

        def view(s):
            yield CodeEditor(Doc.text, key="main", language="py", **LSP.hooks("main.py", s.text, Doc.problems))

    For the servers installed on the machine, picked by the language of the file, use `LanguageServers`.

    `command` is the argv list of the server, started without a shell. It comes from your code, never from the page.
    `root` is the workspace folder (sent as `rootUri`; the process itself runs in the app's working folder).

    `hooks(path, text, diagnostics)` goes in the view: it starts the server on its first call, opens `path` (relative
    to `root`) and sends the whole `text` again when it changed (full sync). It returns `on_hover`, `on_complete`,
    `on_definition` and, given a field of `tuple[CodeDiagnostic, ...]`, `diagnostics=` with its value. The server's
    diagnostics arrive on another thread and are written to that field with `app.post`, so the view updates like
    after any event; without `app` they are dropped.

    A request waits at most `timeout` seconds and blocks the handler queue meanwhile. A server that is missing, cannot
    start or dies is logged once and every hook answers nothing; the app goes on. `close()` stops it (`shutdown`,
    `exit`, then a kill); it also runs when the interpreter exits. A later `hooks` call starts a new one.

    Columns: the editor and LSP both count UTF-16 code units, so positions go through unchanged. Go to definition
    jumps only inside the same file; for another one call `definition(path, position)` in your own `on_definition`.
    Not covered: incremental sync, pull diagnostics, rename, code actions, formatting, signature help, snippets
    (a snippet completion types its label), completions that add an import (they are left out).
    """

    def __init__(
        self,
        command: Sequence[str],
        *,
        root: str | os.PathLike[str] = ".",
        app: App[Any] | None = None,
        timeout: float = REQUEST_S,
    ) -> None:
        if isinstance(command, (str, bytes)) or not command or not all(isinstance(a, str) and a for a in command):
            raise ValueError("LanguageServer: command must be a non-empty list of texts (the argv), not one text")
        if not 0 < timeout <= REQUEST_S * 10:
            raise ValueError(f"LanguageServer: timeout must be from 0 to {REQUEST_S * 10} seconds, got {timeout!r}")
        self.command = tuple(command)
        self.root = Path(root).resolve()
        self.app = app
        self.timeout = timeout
        self._rpc: Rpc | None = None
        self._failed = False  # could not start: no new try until `close`
        self._ready = False  # the `initialize` answer came
        self._queue: list[tuple[str, Any]] = []  # notifications sent before that
        self._docs: dict[str, _Doc] = {}  # uri -> document
        self._lock = threading.Lock()

    @property
    def running(self) -> bool:
        """The server started, answered `initialize` and is still alive."""
        return self._ready and self.alive

    @property
    def alive(self) -> bool:
        """The process runs; it may still be starting."""
        return self._rpc is not None and self._rpc.alive

    @property
    def documents(self) -> tuple[str, ...]:
        """The paths open in the server."""
        with self._lock:
            return tuple(doc.path for doc in self._docs.values())

    # ------------------------------------------------------------ for the view

    def hooks(self, path: str, text: str, diagnostics: Any = None) -> dict[str, Any]:
        """The `CodeEditor` arguments for the document `path` holding `text`; see the class docstring."""
        current, setter = bind(diagnostics, kind="LanguageServer") if diagnostics is not None else ((), None)
        self.sync(path, text, setter)

        hooks = answers(self, path)
        if diagnostics is not None:
            hooks["diagnostics"] = current
        return hooks

    def hover(self, path: str, position: CodePosition) -> str | None:
        """The hover text at `position`, plain (Markdown fences removed), or `None`."""
        return convert.hover_text(self._request("textDocument/hover", path, position))

    def complete(self, path: str, position: CodePosition) -> list[CodeCompletion]:
        return convert.completions(self._request("textDocument/completion", path, position))

    def definition(self, path: str, position: CodePosition) -> tuple[str, CodeLocation] | None:
        """(path, place) of the definition: `path` itself when it is in the same document, else the file path."""
        found = convert.location(self._request("textDocument/definition", path, position))
        if found is None:
            return None
        uri, where = found
        return (path if uri == self._uri(path) else convert.uri_path(uri)), where

    def close_document(self, path: str) -> None:
        """Tell the server `path` is closed (`didClose`)."""
        uri = self._uri(path)
        with self._lock:
            doc = self._docs.pop(uri, None)
        if doc is not None:
            self._notify("textDocument/didClose", {"textDocument": {"uri": uri}})

    def close(self) -> None:
        """Stop the server and forget the documents; safe to call when it is not running."""
        with self._lock:
            rpc, ready = self._rpc, self._ready
            self._rpc, self._ready, self._failed = None, False, False
            self._queue.clear()
            self._docs.clear()
        if rpc is not None:
            atexit.unregister(self.close)
            rpc.close(graceful=ready)

    # ------------------------------------------------------------ inside

    def _uri(self, path: str) -> str:
        return (self.root / path).resolve().as_uri()

    def sync(self, path: str, text: str, setter: Write | None) -> None:
        uri = self._uri(path)
        with self._lock:
            doc = self._docs.get(uri)
            if doc is not None and doc.text == text:
                doc.setter = setter
                return
            if doc is None:
                doc = self._docs[uri] = _Doc(path, 1, text, setter)
                language = resolve_language(path) or "plaintext"
                params = {"uri": uri, "languageId": LANGUAGE_IDS.get(language, language), "version": 1, "text": text}
                message = ("textDocument/didOpen", {"textDocument": params})
            else:
                doc.version, doc.text, doc.setter = doc.version + 1, text, setter
                change = {"textDocument": {"uri": uri, "version": doc.version}, "contentChanges": [{"text": text}]}
                message = ("textDocument/didChange", change)
        self._start()
        self._notify(*message)

    def _start(self) -> None:
        with self._lock:
            if self._rpc is not None or self._failed:
                return
            rpc = Rpc(self.command, self._handle, lambda: self._ended(rpc))
            try:
                rpc.start()
            except OSError as exc:
                self._failed = True
                log.warning("language server %s did not start: %s", self.command[0], exc)
                return
            self._rpc = rpc
        atexit.register(self.close)
        rpc.call("initialize", self._initialize_params(), self._initialized(rpc))

    def _initialize_params(self) -> dict[str, Any]:
        uri = self.root.as_uri()
        document = {
            "synchronization": {"didSave": False},
            "completion": {"completionItem": {"snippetSupport": False}},
            "hover": {"contentFormat": ["plaintext", "markdown"]},
            "definition": {},
            "publishDiagnostics": {},
        }
        return {
            "processId": os.getpid(),
            "clientInfo": {"name": "ardor"},
            "rootUri": uri,
            "rootPath": str(self.root),
            "workspaceFolders": [{"uri": uri, "name": self.root.name or uri}],
            "capabilities": {"textDocument": document},
        }

    def _initialized(self, rpc: Rpc) -> Callable[[Any], None]:
        def done(result: Any) -> None:  # on the reader thread
            if result is None:
                if self._rpc is rpc:  # not closed by us while it was starting
                    log.warning("language server %s did not initialize", self.command[0])
                return
            with self._lock:
                if self._rpc is not rpc:
                    return  # closed meanwhile
                rpc.notify("initialized", {})
                for method, params in self._queue:
                    rpc.notify(method, params)
                self._queue.clear()
                self._ready = True
            if self.app is not None:  # `running` changed, which no field shows
                self.app.post(redraw, key=("lsp-ready", id(self)))

        return done

    def _ended(self, rpc: Rpc) -> None:
        """The process left, on the reader thread. If we did not close it, what it had found goes away."""
        with self._lock:
            if self._rpc is not rpc:
                return
            setters = [doc.setter for doc in self._docs.values() if doc.setter]
        if self.app is not None:
            for setter in setters:
                self.app.post(setter, ())
            self.app.post(redraw)

    def _notify(self, method: str, params: Any) -> None:
        with self._lock:
            rpc = self._rpc
            if rpc is None or not rpc.alive:
                return
            if not self._ready:
                self._queue.append((method, params))
                return
        rpc.notify(method, params)

    def _request(self, method: str, path: str, position: CodePosition) -> Any:
        rpc = self._rpc
        if rpc is None or not self.running:
            return None
        where = {"line": position.line - 1, "character": position.column - 1}
        return rpc.request(method, {"textDocument": {"uri": self._uri(path)}, "position": where}, self.timeout)

    def _handle(self, method: str, params: Any) -> None:
        """A notification of the server, on the reader thread: only diagnostics matter. The state is never touched
        here; the field is written by `app.post`, on the handler queue."""
        if method != "textDocument/publishDiagnostics" or not isinstance(params, dict):
            return
        uri = params.get("uri")
        with self._lock:
            doc = self._docs.get(uri) if isinstance(uri, str) else None
            setter = doc.setter if doc else None
        if setter is not None and self.app is not None:
            self.app.post(setter, convert.diagnostics(params.get("diagnostics")), key=("lsp", id(self), uri))


def redraw(_state: Any) -> None:
    """A handler that builds the view again although no field changed: it shows what a server said or is."""
    _sink("redraw").actions.append(lambda session: session._refresh())


def answers(server: LanguageServer, path: str) -> dict[str, Any]:
    """The three question hooks, answered by `server`."""

    def on_hover(_state: Any, position: CodePosition) -> str | None:
        return server.hover(path, position)

    def on_complete(_state: Any, position: CodePosition, _prefix: str) -> list[CodeCompletion]:
        return server.complete(path, position)

    def on_definition(_state: Any, position: CodePosition) -> CodeLocation | None:
        found = server.definition(path, position)
        return found[1] if found and found[0] == path else None

    return {"on_hover": on_hover, "on_complete": on_complete, "on_definition": on_definition}
