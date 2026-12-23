"""`LanguageServers`: the servers and linters of this machine, picked by the language of each file."""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..components.code_editor import DIAGNOSTICS_MAX, CodeDiagnostic
from ..tree import Setter, bind
from .known import KnownServer, installed_servers
from .server import LanguageServer, Write, answers, redraw

if TYPE_CHECKING:
    from ..app import App


class LanguageServers:
    """The language servers and linters installed on this machine, behind the `CodeEditor` hooks.

        LSP = LanguageServers(root=project)
        app = App(Doc(), view)
        LSP.app = app  # diagnostics reach the state through `app.post`

        def view(s):
            yield CodeEditor(Doc.text, key="main", language=s.path, **LSP.hooks(s.path, s.text, Doc.problems))

    ardor ships no server: it knows the usual ones of each language (`known_servers`) and starts those it finds on the
    PATH (`installed_servers`). For a file it runs the first language server found (types, completion, hover, go to
    definition) and every linter found, and joins their problems: `ty` or `pyright` with `ruff` for Python.

    `hooks(path, text, diagnostics, use=...)` is `LanguageServer.hooks` for all of them. `use` names the servers to run
    instead (`("pyright", "ruff")`; `()` for none); a name that is unknown for the language or not installed is ignored,
    so it can come from a setting of the user. A server left without files is stopped. With no language server for the
    file there is no `on_complete`, and the editor suggests on its own.

    For a server that is not in the list, or with other arguments, use `LanguageServer([command, ...])`.
    """

    def __init__(self, *, root: str | os.PathLike[str] = ".", app: App[Any] | None = None) -> None:
        self.root = root
        self.app = app
        self._servers: dict[str, LanguageServer] = {}  # name -> server
        self._installed: dict[str, tuple[KnownServer, ...]] = {}  # path -> what the PATH had for it
        # full path -> server name -> its problems, `None` until it reports
        self._found: dict[Path, dict[str, tuple[CodeDiagnostic, ...] | None]] = {}

    def names(self, path: str, use: Sequence[str] | None = None) -> tuple[str, ...]:
        """The servers `hooks` runs for `path`, the language server first."""
        return tuple(server.name for server in self._pick(path, use))

    def running(self, path: str) -> tuple[str, ...]:
        """The servers that have `path` open and already answer."""
        return tuple(n for n in self._found.get(self._key(path), ()) if n in self._servers and self._servers[n].running)

    def hooks(self, path: str, text: str, diagnostics: Any = None, use: Sequence[str] | None = None) -> dict[str, Any]:
        """The `CodeEditor` arguments for `path` holding `text`; see the class docstring."""
        setter = bind(diagnostics, kind="LanguageServers")[1] if diagnostics is not None else None
        picked = self._pick(path, use)
        self._drop(path, {server.name for server in picked}, setter)
        found = self._found.setdefault(self._key(path), {}) if picked else {}
        for known in picked:
            found.setdefault(known.name, None)
            self._server(known).sync(path, text, self._joined(path, known.name, setter))
        hooks: dict[str, Any] = {}
        main = next((self._servers[s.name] for s in picked if not s.lint), None)
        if main is not None and main.alive:  # one that did not start leaves the suggestions to the editor
            hooks = answers(main, path)
        if diagnostics is not None:
            hooks["diagnostics"] = self._problems(path)
        return hooks

    def close_document(self, path: str) -> None:
        """Close `path` in its servers; those left without files stop."""
        self._drop(path, set(), None)

    def close(self) -> None:
        """Stop every server; a later `hooks` call starts them again."""
        for server in self._servers.values():
            server.close()
        self._servers.clear()
        self._found.clear()
        self._installed.clear()

    # ------------------------------------------------------------ inside

    def _key(self, path: str) -> Path:
        """One key for all the spellings of a path, as the servers have one document for them."""
        return (Path(self.root) / path).resolve()

    def _pick(self, path: str, use: Sequence[str] | None) -> tuple[KnownServer, ...]:
        if path not in self._installed:
            self._installed[path] = installed_servers(path)
        found = self._installed[path]
        if use is not None:
            return tuple(server for server in found if server.name in use)
        main = next((server for server in found if not server.lint), None)
        return tuple(server for server in found if server.lint or server is main)

    def _server(self, known: KnownServer) -> LanguageServer:
        server = self._servers.get(known.name)
        if server is None:
            server = self._servers[known.name] = LanguageServer(known.command, root=self.root)
        server.app = self.app
        return server

    def _problems(self, path: str) -> tuple[CodeDiagnostic, ...]:
        items = [item for found in self._found.get(self._key(path), {}).values() for item in found or ()]
        return tuple(sorted(items, key=lambda d: (d.line, d.column))[:DIAGNOSTICS_MAX])

    def _joined(self, path: str, name: str, setter: Setter | None) -> Write | None:
        """Writes the problems of all the servers when `name` reports its own; runs on the handler queue."""
        if setter is None:
            return None

        def write(state: Any, items: tuple[CodeDiagnostic, ...]) -> None:
            found = self._found.get(self._key(path))
            if found is not None and name in found:  # still in use for this file
                if found[name] is None:  # the field may hold the same from before, and then nothing would be drawn
                    redraw(state)
                found[name] = items
                setter(state, self._problems(path))

        return write

    def _drop(self, path: str, keep: set[str], setter: Setter | None) -> None:
        """Close `path` in the servers that are not in `keep`."""
        found = self._found.get(self._key(path), {})
        gone = [name for name in found if name not in keep]
        for name in gone:
            had = found.pop(name)
            server = self._servers[name]
            server.close_document(path)
            if not server.documents:
                server.close()
                del self._servers[name]
            if had and setter is not None and self.app is not None:
                self.app.post(setter, self._problems(path), key=("lsp", id(self), path))
        if not found:
            self._found.pop(self._key(path), None)
