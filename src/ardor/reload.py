"""`--dev`: reload the app when a project .py file is saved, without closing the window.

Watches by `mtime` (one thread, every `POLL_S`) the main file and the modules of the same project that it
imported (nothing from the library or site-packages). On save, it imports everything again in a clean
`sys.modules` and lets the main script build a new `App` (`App.run()` only hands over the app, it opens no other
window). On an error (syntax, import, the view): a toast shows the error and the app keeps the previous version,
which was not touched.

The state is kept when the `State` classes have the same fields; otherwise the app restarts from the initial
state (and runs `on_start` again) and a toast says so. Limits: the main script runs again (what it does outside
the `App` too); `every()` and running tasks from the old code are not reattached; changing only a field's type
(same name) is not seen as incompatible.
"""

from __future__ import annotations

import dataclasses
import importlib
import logging
import sys
import threading
import traceback
import types
from collections.abc import Callable
from importlib.machinery import SourceFileLoader
from importlib.util import cache_from_source
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .state import State

if TYPE_CHECKING:
    from .app import App
    from .session import Session

log = logging.getLogger("ardor")
POLL_S = 0.3
_ARDOR_DIR = Path(__file__).resolve().parent
_captured: list[Any] | None = None  # while reloading, the main script's App.run() hands the app over here


def capture(app: App[Any]) -> bool:
    """Called by `App.run()`: during a reload it keeps the app and says not to open a window."""
    if _captured is None:
        return False
    _captured.append(app)
    return True


class IncompatibleStateError(Exception):
    """The old state does not fit the new classes."""


# ---------------------------------------------------------------- project modules


def _project_files(root: Path) -> dict[str, Path]:
    """The loaded .py modules that live in `root` (excluding the library, site-packages and .venv)."""
    found: dict[str, Path] = {}
    for name, module in list(sys.modules.items()):
        file = getattr(module, "__file__", None)
        if not file or not file.endswith(".py"):
            continue
        path = Path(file).resolve()
        skip = {"site-packages", ".venv"} & set(path.parts) or path.is_relative_to(_ARDOR_DIR)
        if path.is_relative_to(root) and not skip:
            found[name] = path
    return found


def import_app(root: Path) -> tuple[App[Any], Callable[[], None]]:
    """Import the project again and return the `App` the main script built, and how to undo the swap."""
    from .app import JsComponent

    global _captured
    old = _project_files(root)
    saved = {name: sys.modules[name] for name in old}
    registry = list(JsComponent.registry)
    main = saved["__main__"]
    entry = str(main.__file__)
    for path in old.values():
        Path(cache_from_source(str(path))).unlink(missing_ok=True)  # a stale .pyc (mtime in seconds) would mislead

    def undo() -> None:
        for name in [n for n in _project_files(root) if n not in saved]:
            sys.modules.pop(name, None)
        sys.modules.update(saved)
        JsComponent.registry[:] = registry

    for name in saved:
        del sys.modules[name]
    importlib.invalidate_caches()
    fresh = types.ModuleType("__main__")
    fresh.__dict__.update({k: v for k, v in main.__dict__.items() if k.startswith("__") and k != "__dict__"})
    sys.modules["__main__"] = fresh
    _captured = []
    try:
        SourceFileLoader("__main__", entry).exec_module(fresh)  # the app's own script, run as Python runs it
        if not _captured:
            raise RuntimeError("the main script did not call App(...).run(); there is no app to reload")
        app = _captured[-1]
    except BaseException:
        undo()
        raise
    finally:
        _captured = None
    JsComponent.registry[:] = [c for c in registry if c.__module__ not in saved] + [
        c for c in JsComponent.registry if c not in registry
    ]
    return app, undo


# ---------------------------------------------------------------- keeping the state


def _new_class(cls: type) -> type:
    """The class with the same qualified name in the reloaded module."""
    obj: Any = sys.modules.get(cls.__module__)
    for part in cls.__qualname__.split("."):
        obj = getattr(obj, part, None)
    if not isinstance(obj, type) or "<locals>" in cls.__qualname__:
        raise IncompatibleStateError(f"class {cls.__qualname__} no longer exists")
    return obj


def _port(value: Any) -> Any:
    """Carry a value from the old state to the new classes (States, and what is in tuples, lists and dicts)."""
    if isinstance(value, State):
        cls = _new_class(type(value))
        if not issubclass(cls, State):
            raise IncompatibleStateError(f"class {cls.__qualname__} is no longer a State")
        fields = dataclasses.fields(cls)
        old_names = {f.name for f in dataclasses.fields(value)}
        if old_names != {f.name for f in fields} or not all(f.init for f in fields):
            raise IncompatibleStateError(f"the fields of {cls.__qualname__} changed")
        return cls(**{f.name: _port(value.__dict__[f.name]) for f in fields})
    if isinstance(value, (tuple, list, set, frozenset)):
        return type(value)(_port(v) for v in value)
    if isinstance(value, dict):
        return {k: _port(v) for k, v in value.items()}
    return value


def carry_state(old: State, fresh: State) -> tuple[State, str | None]:
    """The old state in the new classes, or the new app's initial one and the reason it restarted."""
    try:
        ported = _port(old)
        if type(ported) is not type(fresh):
            raise IncompatibleStateError("the app state class changed")
    except (IncompatibleStateError, TypeError) as exc:
        return fresh, str(exc)
    return ported, None


# ---------------------------------------------------------------- the watcher


class Reloader:
    """Watch the project files and reload the session on save."""

    def __init__(self, session: Session, root: Path | None = None) -> None:
        if root is None:
            main = getattr(sys.modules.get("__main__"), "__file__", None)
            if main is None:
                raise RuntimeError("no main file to watch (run from the interpreter?)")
            root = Path(main).resolve().parent
        self.session = session
        self.root = root
        self.seen = self._mtimes()

    def _mtimes(self) -> dict[Path, int]:
        stats: dict[Path, int] = {}
        for path in _project_files(self.root).values():
            try:
                stats[path] = path.stat().st_mtime_ns
            except OSError:  # deleted in the middle of a save: the next pass sees the file again
                continue
        return stats

    def start(self) -> None:
        threading.Thread(target=self._loop, name="ardor-reload", daemon=True).start()
        if self.seen:
            log.info("ardor: watching %s to reload on save", self.root)
        else:  # an installed app (`ardor-demo`): its modules live outside the folder of the main file
            log.warning("ardor: --dev found no project file in %s, so nothing reloads on save", self.root)

    def _loop(self) -> None:
        while self.session.worker.is_alive():
            try:
                self.check()
            except Exception:  # the watcher must not die from an error; it goes to the log
                log.exception("ardor: the file watcher failed")
            threading.Event().wait(POLL_S)

    def check(self) -> bool:
        """One pass: reload if a file changed. Returns whether it tried to reload."""
        now = self._mtimes()
        changed = [p for p, m in now.items() if self.seen.get(p, m) != m]
        self.seen = now
        if not changed:
            return False
        log.info("ardor: reloading (%s)", ", ".join(sorted(p.name for p in changed)))
        self.session.submit(self._reload).result()
        self.seen = self._mtimes()  # files the new version started importing become the baseline
        return True

    def _reload(self) -> None:
        session = self.session
        try:
            app, undo = import_app(self.root)
        except Exception as exc:
            self._fail(exc)
            return
        app.dev = session.app.dev
        state, reason = carry_state(session.state, app.state)
        if not session.reload(app, state, restarted=reason is not None):
            undo()
            return
        text, description = ("Reloaded", None) if reason is None else ("Reloaded; the state restarted", reason)
        session.notify(text, description)

    def _fail(self, exc: BaseException) -> None:
        log.error("ardor: reload error:\n%s", "".join(traceback.format_exception(exc)))
        self.session.notify(
            "Reload failed: the app keeps the previous version", f"{type(exc).__name__}: {exc}", tone="destructive"
        )


def watch(session: Session) -> None:
    """Turn on reload-on-save (`--dev`). With no main file to watch, warn and carry on without reloading."""
    try:
        Reloader(session).start()
    except RuntimeError as exc:
        log.warning("ardor: %s", exc)
