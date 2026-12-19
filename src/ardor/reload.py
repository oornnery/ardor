"""`--dev`: recarrega a app ao salvar um arquivo .py do projeto, sem fechar a janela.

Vigia por `mtime` (uma thread, a cada `POLL_S`) o arquivo principal e os módulos do mesmo projeto que ele
importou (nada da lib nem de site-packages). Ao salvar, importa tudo de novo num `sys.modules` limpo e deixa
o script principal montar uma `App` nova (o `App.run()` só entrega a app, não abre outra janela). Deu erro
(sintaxe, import, a view): um toast mostra o erro e a app continua com a versão anterior, que não foi tocada.

O estado é mantido quando as classes `State` têm os mesmos campos; senão a app recomeça do estado inicial
(e roda `on_start` de novo) e um toast avisa. Limites: o script principal roda de novo (o que ele faz fora da
`App` também); `every()` e tarefas em andamento do código antigo não são religados; mudar só o tipo de um
campo (mesmo nome) não é visto como incompatível.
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
_captured: list[Any] | None = None  # enquanto recarrega, o App.run() do script principal entrega a app aqui


def capture(app: App[Any]) -> bool:
    """Chamado por `App.run()`: durante a recarga guarda a app e diz para não abrir janela."""
    if _captured is None:
        return False
    _captured.append(app)
    return True


class Incompatible(Exception):  # noqa: N818  não é um erro: é o motivo de o estado recomeçar
    """O estado antigo não cabe nas classes novas."""


# ---------------------------------------------------------------- módulos do projeto


def _project_files(root: Path) -> dict[str, Path]:
    """Os módulos .py carregados que moram em `root` (fora da lib, de site-packages e de .venv)."""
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
    """Importa o projeto de novo e devolve a `App` que o script principal montou, e como desfazer a troca."""
    from .app import JsComponent

    global _captured
    old = _project_files(root)
    saved = {name: sys.modules[name] for name in old}
    registry = list(JsComponent.registry)
    main = saved["__main__"]
    entry = str(main.__file__)
    source = Path(entry).read_text(encoding="utf-8")
    for path in old.values():
        Path(cache_from_source(str(path))).unlink(missing_ok=True)  # um .pyc velho (mtime em segundos) enganaria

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
        exec(compile(source, entry, "exec"), fresh.__dict__)  # noqa: S102  o próprio script da app, no --dev  # nosec B102
        if not _captured:
            raise RuntimeError("o script principal não chamou App(...).run(); não há app para recarregar")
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


# ---------------------------------------------------------------- manter o estado


def _new_class(cls: type) -> type:
    """A classe de mesmo nome qualificado no módulo recarregado."""
    obj: Any = sys.modules.get(cls.__module__)
    for part in cls.__qualname__.split("."):
        obj = getattr(obj, part, None)
    if not isinstance(obj, type) or "<locals>" in cls.__qualname__:
        raise Incompatible(f"a classe {cls.__qualname__} não existe mais")
    return obj


def _port(value: Any) -> Any:
    """Leva um valor do estado antigo para as classes novas (States, e o que há em tuplas, listas e dicts)."""
    if isinstance(value, State):
        cls = _new_class(type(value))
        fields = dataclasses.fields(cls)  # ty: ignore[invalid-argument-type]
        old_names = {f.name for f in dataclasses.fields(value)}
        if old_names != {f.name for f in fields} or not all(f.init for f in fields):
            raise Incompatible(f"os campos de {cls.__qualname__} mudaram")
        return cls(**{f.name: _port(value.__dict__[f.name]) for f in fields})
    if isinstance(value, (tuple, list, set, frozenset)):
        return type(value)(_port(v) for v in value)
    if isinstance(value, dict):
        return {k: _port(v) for k, v in value.items()}
    return value


def carry_state(old: State, fresh: State) -> tuple[State, str | None]:
    """O estado antigo nas classes novas, ou o inicial da app nova e o motivo de ter recomeçado."""
    try:
        ported = _port(old)
        if type(ported) is not type(fresh):
            raise Incompatible("a classe do estado da app mudou")
    except (Incompatible, TypeError) as exc:
        return fresh, str(exc)
    return ported, None


# ---------------------------------------------------------------- o vigia


class Reloader:
    """Vigia os arquivos do projeto e recarrega a sessão ao salvar."""

    def __init__(self, session: Session, root: Path | None = None) -> None:
        main = getattr(sys.modules.get("__main__"), "__file__", None)
        if root is None and main is None:
            raise RuntimeError("sem arquivo principal para vigiar (rodou pelo interpretador?)")
        self.session = session
        self.root = root or Path(main).resolve().parent  # ty: ignore[invalid-argument-type]
        self.seen = self._mtimes()

    def _mtimes(self) -> dict[Path, int]:
        stats: dict[Path, int] = {}
        for path in _project_files(self.root).values():
            try:
                stats[path] = path.stat().st_mtime_ns
            except OSError:  # apagado no meio de um salvar: a próxima volta vê o arquivo de novo
                continue
        return stats

    def start(self) -> None:
        threading.Thread(target=self._loop, name="ardor-reload", daemon=True).start()
        log.info("ardor: vigiando %s para recarregar ao salvar", self.root)

    def _loop(self) -> None:
        while self.session.worker.is_alive():
            try:
                self.check()
            except Exception:  # a vigia não pode morrer por um erro; ele vai para o log
                log.exception("ardor: a vigia de arquivos falhou")
            threading.Event().wait(POLL_S)

    def check(self) -> bool:
        """Uma volta: recarrega se algum arquivo mudou. Devolve se tentou recarregar."""
        now = self._mtimes()
        changed = [p for p, m in now.items() if self.seen.get(p, m) != m]
        self.seen = now
        if not changed:
            return False
        log.info("ardor: recarregando (%s)", ", ".join(sorted(p.name for p in changed)))
        self.session.submit(self._reload).result()
        self.seen = self._mtimes()  # arquivos que a versão nova passou a importar entram como base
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
        text, description = ("Recarregado", None) if reason is None else ("Recarregado; o estado recomeçou", reason)
        session.notify(text, description)

    def _fail(self, exc: BaseException) -> None:
        log.error("ardor: erro ao recarregar:\n%s", "".join(traceback.format_exception(exc)))
        self.session.notify(
            "Erro ao recarregar: a app segue na versão anterior", f"{type(exc).__name__}: {exc}", tone="destructive"
        )


def watch(session: Session) -> None:
    """Liga a recarga ao salvar (`--dev`). Sem arquivo principal para vigiar, avisa e segue sem recarregar."""
    try:
        Reloader(session).start()
    except RuntimeError as exc:
        log.warning("ardor: %s", exc)
