"""A sessão: estado atual, árvore atual, fila de eventos e o lote de patches.

Os transportes (nativo e web) só chamam `ready`, `event` e `rows`, e recebem mensagens por `transport.send`.
Tudo o que muda o estado roda numa única thread de trabalho, um evento por vez, na ordem de chegada. Handlers
`async def` rodam num loop asyncio à parte e entregam o que mudaram à thread de trabalho a cada `await`.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
import queue
import threading
import traceback
from collections.abc import Callable, Coroutine, Generator
from concurrent.futures import Future, ThreadPoolExecutor
from functools import cache
from itertools import count
from typing import TYPE_CHECKING, Any, Protocol

from .effects import BACK, Effects, _current, _route
from .state import State, field_names, find_path, read_path, write_path
from .tree import UNSET, Callback, Node, build, diff, iter_nodes

if TYPE_CHECKING:
    from .app import App

log = logging.getLogger("ardor")
_STOP = object()
WORKERS = 4  # threads para background() e diálogos de arquivo


class Transport(Protocol):
    def send(self, message: dict[str, Any]) -> None: ...
    def window(self, action: str, arg: Any) -> None: ...
    def file_dialog(self, kind: str, options: dict[str, Any]) -> Any: ...
    def close(self) -> None: ...


@cache
def _positional_count(fn: Callable[..., Any]) -> int:
    """Quantos argumentos posicionais o handler aceita (decide se recebe o valor do evento)."""
    try:
        params = inspect.signature(fn).parameters.values()
    except TypeError, ValueError:
        return 2
    if any(p.kind is p.VAR_POSITIONAL for p in params):
        return 99
    return sum(p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD) and p.default is p.empty for p in params)


def _owner(fn: Callable[..., Any]) -> type | None:
    """A classe onde o handler foi definido (`Settings.toggle` → Settings), para achar o sub-estado certo."""
    qualname = getattr(fn, "__qualname__", "")
    module = inspect.getmodule(fn)
    if "." not in qualname or module is None or "<locals>" in qualname:
        return None  # shortcut: handlers definidos dentro de funções rodam na raiz
    obj: Any = module
    for part in qualname.split(".")[:-1]:
        obj = getattr(obj, part, None)
    return obj if isinstance(obj, type) and issubclass(obj, State) else None


def _rebase_into(draft: State, current: State) -> None:
    """Copia o estado atual para o rascunho, mantendo os sub-rascunhos que o handler ainda segura."""
    for name in field_names(current):
        value = current.__dict__[name]
        mine = draft.__dict__.get(name)
        if isinstance(mine, State) and not mine.is_frozen and isinstance(value, State):
            _rebase_into(mine, value)
        else:
            draft.__dict__[name] = value


def _attach(draft: State, path: tuple[str | int, ...], target: State) -> None:
    """Põe o sub-rascunho do handler async dentro do rascunho raiz (que o `_Steps` grava a cada `await`)."""
    names = [step for step in path if isinstance(step, str)]
    if len(names) != len(path):
        raise TypeError("handler async de um item de lista (tupla) não é suportado; use um método da classe pai")
    node = draft
    for name in names[:-1]:
        node = getattr(node, name)  # ler um sub-estado congelado num rascunho já o torna rascunho
    node.__dict__[names[-1]] = target


class Session:
    def __init__(self, app: App[Any], transport: Transport) -> None:
        self.app = app
        self.transport = transport
        self.state: State = app.state
        self.page = app.start  # página atual (App(pages=...)); None numa app com `view=`
        self.history: list[str] = []
        self.theme = app.theme
        self.tree: Node | None = None
        self.ids = count(1)
        self.handlers: dict[int | str, dict[str, Callback]] = {}
        self.data_nodes: dict[int, Node] = {}
        self.lazy_cache: dict[Any, Node] = {}
        self.tables: dict[int, int] = {}
        self.rows_kept: list[Any] = []
        self.dialogs = count(1)
        self.timers: dict[Any, threading.Event] = {}
        self.tasks: dict[Any, tuple[threading.Event, Future[Any]]] = {}  # chave → (descartada?, futuro)
        self.closed = False
        self.lock = threading.RLock()
        self.jobs: queue.Queue[Any] = queue.Queue()
        self.executor = ThreadPoolExecutor(WORKERS, thread_name_prefix="ardor-bg")
        self.loop: asyncio.AbstractEventLoop | None = None
        self.started = False
        self.pending = 0  # tarefas fora da fila (background, async, diálogos); o Tester espera chegar a zero
        self._pending_lock = threading.Lock()
        self.worker = threading.Thread(target=self._work, name="ardor-worker", daemon=True)
        self.worker.start()

    # ------------------------------------------------------------ chamados pelos transportes (qualquer thread)

    def submit(self, fn: Callable[..., Any], *args: Any) -> Future[Any]:
        future: Future[Any] = Future()
        self.jobs.put((future, fn, args))
        return future

    def ready(self) -> None:
        self.submit(self._mount)

    def event(self, node_id: int | str, name: str, data: Any = None) -> None:
        self.submit(self._event, node_id, name, data)

    def drop(self, node_id: int | str, paths: list[str]) -> None:
        """Arquivos soltos numa área (só o transporte nativo sabe o caminho; a página nunca manda `drop`)."""
        self.submit(self._drop, node_id, paths)

    def rows(self, node_id: int, start: int, end: int) -> dict[str, Any]:
        with self.lock:
            node = self.data_nodes.get(node_id)
            if node is None or not hasattr(node, "slice_rows"):
                return {"rows": [], "count": 0}
            return node.slice_rows(start, end)  # ty: ignore[not-callable]

    def apply_handler(self, fn: Callable[..., Any], data: Any = UNSET, value: Any = UNSET) -> None:
        """Roda um handler fora de um evento da página (menu nativo, timer). Chamar pela fila: `submit`."""
        self._apply(Callback(fn, value), data)

    def close(self) -> None:
        """Roda `on_close` uma vez, pela fila, e espera terminar. Os transportes chamam ao fechar a janela."""
        if self.closed or self.app.on_close is None:
            return
        self.closed = True
        self.submit(self.apply_handler, self.app.on_close).result()

    def stop(self) -> None:
        self.close()
        for flag in self.timers.values():
            flag.set()
        self.jobs.put(_STOP)
        self.executor.shutdown(wait=False, cancel_futures=True)
        if self.loop is not None:
            self.loop.call_soon_threadsafe(self.loop.stop)

    def _track(self, delta: int) -> None:
        with self._pending_lock:
            self.pending += delta

    def drain(self) -> None:
        """Espera a fila esvaziar (os testes usam para ver o resultado de um evento)."""
        self.submit(lambda: None).result()

    # ------------------------------------------------------------ thread de trabalho

    def _work(self) -> None:
        while (job := self.jobs.get()) is not _STOP:
            future, fn, args = job
            try:
                with self.lock:
                    result = fn(*args)
            except Exception as exc:  # um erro não pode parar a fila
                self._report(exc)
                future.set_exception(exc)
            else:
                future.set_result(result)

    def _show(self, tree: Node) -> None:
        self.tree = tree
        self.transport.send({"op": "mount", "tree": tree.to_json(), **self.app.page_config(self.theme)})

    def reload(self, app: App[Any], state: State, *, restarted: bool) -> bool:
        """Troca a app (e o estado) por uma recarregada e remonta a tela. Se a view nova quebra, tudo volta."""
        before = (self.app, self.state, self.page, self.history, self.tree, self.lazy_cache)
        self.app, self.state, self.tree, self.lazy_cache = app, state, None, {}
        if restarted or self.page not in app.pages:
            self.page, self.history = app.start, []
        tree = self._render_tree()
        if tree is None:  # o erro da view já foi para a tela
            self.app, self.state, self.page, self.history, self.tree, self.lazy_cache = before
            return False
        self._show(tree)
        if restarted and app.on_start is not None:
            self._apply(Callback(app.on_start), UNSET)
        return True

    def notify(self, text: str, description: str | None = None, tone: str = "default") -> None:
        """Um toast que não vem de um handler (avisos da própria lib)."""
        toast = {"text": text, "tone": tone, "description": description, "duration": 8 if tone == "destructive" else 3}
        self.transport.send({"op": "patch", "patches": [["toast", toast]]})

    def _mount(self) -> None:
        self.tree = None
        self.lazy_cache = {}
        tree = self._render_tree()
        if tree is None:
            return
        self._show(tree)
        if not self.started:
            self.started = True
            if self.app.on_start is not None:
                self._apply(Callback(self.app.on_start), UNSET)

    def _drop(self, node_id: int | str, paths: list[str]) -> None:
        callback = self.handlers.get(node_id, {}).get("drop")
        if callback is not None:
            self._apply(callback, list(paths))

    def _event(self, node_id: int | str, name: str, data: Any) -> None:
        if name == "drop":
            return  # a página só diz o que o navegador sabe; o caminho de arquivo vem do transporte, por `drop()`
        if node_id == "app":
            callback = self.app.keys.get(data) if name == "key" else None
            if callback is not None:
                self._apply(Callback(callback), UNSET)
            return
        callback = self.handlers.get(node_id, {}).get(name)
        if callback is None:
            return
        node = self.data_nodes.get(node_id) if isinstance(node_id, int) else None
        if node is not None:
            data = node.transform_event(name, data)
        if isinstance(node_id, str):
            self.handlers.pop(node_id, None)  # diálogos respondem uma vez só
        if callback.fn is not None:
            self._apply(callback, data)

    # ------------------------------------------------------------ rodar um handler

    def _target(self, fn: Callable[..., Any], draft: State) -> tuple[State, tuple[str | int, ...]]:
        """Em qual estado o handler roda: a raiz, o sub-estado da classe dele, ou a instância de `item.toggle`."""
        instance = getattr(fn, "__self__", None)
        if isinstance(instance, State):
            if instance is self.state:
                return draft, ()
            path = find_path(draft, instance)  # pela identidade: o item exato daquela linha da lista
            if path is None:
                raise LookupError(
                    f"{getattr(fn, '__qualname__', fn)}: esse {type(instance).__name__} não está mais no estado"
                )
        else:
            owner = _owner(fn)
            if owner is None or isinstance(draft, owner):
                return draft, ()
            path = find_path(draft, owner)
            if path is None:
                raise LookupError(f"{getattr(fn, '__qualname__', fn)}: não há um {owner.__name__} no estado da app")
        return read_path(draft, path).draft(), path

    def _call(self, callback: Callback, data: Any, draft: State) -> Any:
        fn = getattr(callback.fn, "__func__", callback.fn)
        target, path = self._target(callback.fn, draft)
        args = [] if callback.value is UNSET else [callback.value]
        if data is not UNSET:
            args.append(callback.clean(data) if callback.clean else data)
        result = fn(target, *args[: max(_positional_count(fn) - 1, 0)])
        if not path:
            return result
        if inspect.iscoroutine(result):
            try:
                _attach(draft, path, target)  # o sub-estado fica no rascunho raiz: cada await grava ali
            except TypeError:
                result.close()
                raise
            return result
        write_path(draft, path, (result if isinstance(result, State) else target).freeze())
        return None

    def _apply(self, callback: Callback, data: Any) -> None:
        effects = self._effects()
        draft = self.state.draft()
        token = _current.set(effects)
        try:
            result = self._call(callback, data, draft)
        except Exception as exc:
            self._report(exc)  # rascunho e efeitos descartados: o estado fica como estava
            return
        finally:
            _current.reset(token)
        if inspect.iscoroutine(result):
            self._start_async(result, draft)  # o corpo só começa a rodar no loop async
            return
        self._commit(result.freeze() if isinstance(result, State) else draft.freeze(), effects)

    def _commit(self, new_state: State, effects: Effects) -> None:
        patches: list[list[Any]] = []
        if new_state != self.state:
            self.state = new_state
            patches = self._rerender()
        for action in effects.actions:
            action(self)
        patches.extend(effects.patches)
        if patches:
            self.transport.send({"op": "patch", "patches": patches})

    # ------------------------------------------------------------ montar e comparar

    def _effects(self) -> Effects:
        return Effects(pages=tuple(self.app.pages), page=self.page)

    def _build(self) -> tuple[Node, Any]:
        token = _route.set((self.page, self.app.pages[self.page]) if self.page is not None else None)
        try:
            return build(self.app.view, self.state, self.lazy_cache, self.tables)
        finally:
            _route.reset(token)

    def go(self, page: str | int) -> None:
        """Troca de página (`navigate`): lembra a anterior para o `-1` e manda só o que mudou na tela."""
        if page == BACK:
            if not self.history:
                return
            target = self.history.pop()
        elif page == self.page:
            return
        else:
            target = str(page)
            if target not in self.app.pages:
                raise ValueError(f"navigate({page!r}): página desconhecida ({', '.join(self.app.pages)})")
            if self.page is not None:
                self.history.append(self.page)
        self.page = target
        patches = self._rerender()
        if patches:
            self.transport.send({"op": "patch", "patches": patches})

    def _render_tree(self) -> Node | None:
        try:
            tree, builder = self._build()
        except Exception as exc:
            self._report(exc)  # a tela anterior continua
            return None
        self.lazy_cache, self.tables, self.rows_kept = builder.lazy_next, builder.tables_next, builder.rows_kept
        if self.tree is None:
            self._assign_all(tree)
        self._index(tree)
        return tree

    def _assign_all(self, tree: Node) -> None:
        for node in iter_nodes(tree):
            node.id = next(self.ids)

    def _rerender(self) -> list[list[Any]]:
        old = self.tree
        tree, builder = None, None
        try:
            tree, builder = self._build()
        except Exception as exc:
            self._report(exc)
            return []
        patches: list[list[Any]] = []
        if old is None:
            self._assign_all(tree)
        else:
            diff(old, tree, self.ids, patches)
        self.lazy_cache, self.tables, self.rows_kept = builder.lazy_next, builder.tables_next, builder.rows_kept
        self.tree = tree
        self._index(tree)
        return patches

    def _index(self, tree: Node) -> None:
        dialogs: dict[int | str, dict[str, Callback]] = {k: v for k, v in self.handlers.items() if isinstance(k, str)}
        self.handlers = dialogs
        self.data_nodes = {}
        for node in iter_nodes(tree):
            if node.events:
                self.handlers[node.id] = node.events
            if node.data is not None:
                self.data_nodes[node.id] = node

    # ------------------------------------------------------------ async

    def _start_async(self, coro: Coroutine[Any, Any, Any], draft: State) -> None:
        if self.loop is None:
            self.loop = asyncio.new_event_loop()
            threading.Thread(target=self.loop.run_forever, name="ardor-async", daemon=True).start()
        self._track(1)
        future = asyncio.run_coroutine_threadsafe(self._drive(coro, draft), self.loop)
        future.add_done_callback(lambda _: self._track(-1))

    def _call_in_worker(self, fn: Callable[..., Any], *args: Any) -> Any:
        """Roda na thread da fila e espera (do loop async): mantém um evento por vez."""
        return self.submit(fn, *args).result()

    async def _drive(self, coro: Coroutine[Any, Any, Any], draft: State) -> None:
        try:
            await _Steps(self, coro, draft)
        except Exception as exc:
            self._call_in_worker(self._report, exc)

    def _commit_draft(self, draft: State, effects: Effects) -> None:
        self._commit(draft.snapshot(), effects)

    def _rebase(self, draft: State) -> None:
        """Depois do await, o rascunho passa a refletir o estado atual (outros eventos podem ter mudado algo)."""
        _rebase_into(draft, self.state)

    # ------------------------------------------------------------ efeitos que precisam da sessão

    def set_theme(self, mode: str) -> None:
        self.theme = mode
        self.transport.send({"op": "patch", "patches": [["theme", mode]]})

    def open_dialog(self, kind: str, props: dict[str, Any], answers: dict[str, tuple[Any, Any]]) -> None:
        dialog_id = f"dialog-{next(self.dialogs)}"
        self.handlers[dialog_id] = {name: Callback(fn, value) for name, (fn, value) in answers.items()}
        self.transport.send({"op": "patch", "patches": [["dialog", {"id": dialog_id, "kind": kind, **props}]]})

    def run_background(
        self,
        fn: Callable[..., Any],
        args: tuple[Any, ...],
        on_done: Callable[..., Any] | None,
        on_error: Callable[..., Any] | None,
        on_progress: Callable[..., Any] | None,
        key: Any,
    ) -> None:
        dropped = threading.Event()  # `cancel(key)`: o que a tarefa produzir daqui para frente é descartado

        def run() -> Any:
            if not inspect.isgeneratorfunction(fn):
                return fn(*args)
            gen = fn(*args)
            while not dropped.is_set():
                try:
                    value = next(gen)
                except StopIteration as stop:
                    return stop.value
                if on_progress is not None and not dropped.is_set():
                    self.submit(self._apply, Callback(on_progress), value)
            gen.close()
            return None

        def done(future: Future[Any]) -> None:
            self._track(-1)
            if self.tasks.get(key, (None,))[0] is dropped:
                self.tasks.pop(key, None)  # cancel() pode ter tirado a chave em outra thread
            if future.cancelled() or dropped.is_set():
                return
            exc = future.exception()
            if exc is not None:
                if on_error is None:
                    self.submit(self._report, exc)
                else:
                    self.submit(self._apply, Callback(on_error), exc)
            elif on_done is not None:
                self.submit(self._apply, Callback(on_done), future.result())

        self._track(1)
        self.cancel_task(key)
        future = self.executor.submit(run)
        self.tasks[key] = (dropped, future)
        future.add_done_callback(done)

    def cancel_task(self, key: Any) -> None:
        task = self.tasks.pop(key, None)
        if task is not None:
            task[0].set()
            task[1].cancel()

    def set_timer(self, handler: Callable[..., Any], seconds: float | None) -> None:
        old = self.timers.pop(handler, None)
        if old is not None:
            old.set()
        if seconds is None:
            return
        stop = threading.Event()
        self.timers[handler] = stop

        def tick() -> None:
            while not stop.wait(seconds):
                self.submit(self._apply, Callback(handler), UNSET)

        threading.Thread(target=tick, name="ardor-timer", daemon=True).start()

    def file_dialog(self, kind: str, on_pick: Callable[..., Any], options: dict[str, Any]) -> None:
        def ask() -> None:
            try:
                result = self.transport.file_dialog(kind, options)
            except NotImplementedError as exc:
                self.submit(self._report, exc)
                return
            finally:
                self._track(-1)
            if result:
                self.submit(self._apply, Callback(on_pick), result)

        self._track(1)
        self.executor.submit(ask)

    def _report(self, exc: BaseException) -> None:
        log.error("erro na app:\n%s", "".join(traceback.format_exception(exc)))
        text = f"{type(exc).__name__}: {exc}" if self.app.dev else "Algo deu errado"
        self.transport.send(
            {"op": "patch", "patches": [["toast", {"text": text, "tone": "destructive", "duration": 8}]]}
        )


class _Steps:
    """Roda a corrotina do handler dentro de uma Task do asyncio e grava o estado a cada `await`.

    Repassa cada `yield` da corrotina para a Task (futures, sleep e cancelamento funcionam como sempre); antes de
    repassar, grava o rascunho e mostra na tela; quando volta, o rascunho passa a refletir o estado atual.
    """

    def __init__(self, session: Session, coro: Coroutine[Any, Any, Any], draft: State) -> None:
        self.session, self.coro, self.draft = session, coro, draft

    def __await__(self) -> Generator[Any, Any]:
        session, draft = self.session, self.draft
        value: Any = None
        error: BaseException | None = None
        while True:
            effects = session._effects()
            token = _current.set(effects)
            try:
                yielded = self.coro.throw(error) if error is not None else self.coro.send(value)
            except StopIteration:
                session._call_in_worker(session._commit_draft, draft, effects)
                return
            finally:
                _current.reset(token)
            session._call_in_worker(session._commit_draft, draft, effects)
            value, error = None, None
            try:
                value = yield yielded
            except BaseException as exc:  # cancelamento e erros voltam para dentro da corrotina
                error = exc
            session._call_in_worker(session._rebase, draft)
