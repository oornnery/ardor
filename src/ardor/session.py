"""A sessão: estado atual, árvore atual, fila de eventos e o lote de patches.

Os transportes (nativo e web) só chamam `ready`, `event` e `rows`, e recebem mensagens por `transport.send`.
Tudo o que muda o estado roda numa única thread de trabalho, um evento por vez, na ordem de chegada. Handlers
`async def` rodam num loop asyncio à parte e entregam o que mudaram à thread de trabalho a cada `await`.

Cada janela (`Screen`) tem a sua view, o seu transporte, a sua árvore e os seus handlers; o estado é um só.
Uma mudança de estado remonta a view de todas as janelas abertas. Os efeitos de tela de um evento vão para a
janela de onde ele veio (`origin`); o que não vem de uma janela (timer, background, menu) vai para a principal.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
import queue
import threading
import traceback
from collections.abc import Callable, Coroutine, Generator, Sequence
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from functools import cache
from itertools import count
from typing import TYPE_CHECKING, Any, Protocol

from .effects import BACK, FORWARD, MAIN, Effects, Frame, _current, _frame, _route
from .state import State, field_names, find_path, read_path, write_path
from .tree import UNSET, Callback, Node, build, diff, iter_nodes

if TYPE_CHECKING:
    from .app import App

log = logging.getLogger("ardor")
_STOP = object()
WORKERS = 4  # threads para background() e diálogos de arquivo


class Transport(Protocol):
    native: bool  # janela do sistema: sem moldura (`frameless`) só vale com ela

    def send(self, message: dict[str, Any]) -> None: ...
    def window(self, action: str, arg: Any) -> None: ...
    def file_dialog(self, kind: str, options: dict[str, Any]) -> Any: ...
    def open_window(self, session: Session, name: str, options: dict[str, Any]) -> Transport: ...
    def close(self) -> None: ...
    def open_path(self, path: str, *, reveal: bool) -> None: ...


@dataclass(eq=False)
class Screen:
    """Uma janela aberta: a sua view, o seu transporte e o que foi montado nela (o estado é o da sessão)."""

    name: str
    view: Callable[..., Any]
    transport: Transport
    title: str
    frameless: bool = False
    tree: Node | None = None
    handlers: dict[int | str, dict[str, Callback]] = field(default_factory=dict)
    data_nodes: dict[int, Node] = field(default_factory=dict)
    lazy_cache: dict[Any, Node] = field(default_factory=dict)
    tables: dict[int, int] = field(default_factory=dict)
    rows_kept: list[Any] = field(default_factory=list)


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
    node = draft
    for name in path[:-1]:
        node = getattr(node, str(name))  # ler um sub-estado congelado num rascunho já o torna rascunho
    node.__dict__[str(path[-1])] = target


@dataclass(eq=False)
class _ItemLink:
    """Handler async de um item de lista (tupla): o rascunho do item, onde ele está e a última versão gravada.

    Uma tupla não guarda rascunho, então o item é regravado no caminho a cada `await` e reencontrado depois
    pela identidade (outro evento pode ter mexido na lista no meio).
    """

    path: tuple[str | int, ...]
    target: State
    last: State
    size: int  # da lista onde o item está

    def follow(self, draft: State) -> None:
        """Depois do `await`: acha o item de novo, ou levanta se ele saiu da lista."""
        if (path := find_path(draft, self.last)) is not None:
            self.path = path
            return
        try:  # trocado por outro evento: vale o que está no mesmo lugar, se a lista não mudou de tamanho
            items, item = read_path(draft, self.path[:-1]), read_path(draft, self.path)
        except IndexError, KeyError, AttributeError:
            items, item = (), None
        if len(items) != self.size or type(item) is not type(self.last):
            raise LookupError(f"{type(self.last).__name__}: o item do handler async não está mais no estado")
        _rebase_into(self.target, item)
        self.last = item


class Session:
    def __init__(self, app: App[Any], transport: Transport) -> None:
        self.app = app
        self.transport = transport
        self.state: State = app.state
        self.page = app.start  # página atual (App(pages=...)); None numa app com `view=`
        self.history: list[str] = []
        self.undone: list[str] = []  # páginas de onde se voltou: o `navigate(1)` refaz
        self.theme = app.theme
        self.ids = count(1)  # um contador só: os ids não se repetem entre janelas
        frameless = app.frameless and transport.native
        self.screens: dict[str, Screen] = {MAIN: Screen(MAIN, app.view, transport, app.title, frameless)}
        self.origin = MAIN  # a janela do evento que a fila está tratando agora
        self.dialogs = count(1)
        self.timers: dict[Any, threading.Event] = {}
        self.tasks: dict[Any, tuple[threading.Event, Future[Any]]] = {}  # chave → (descartada?, futuro)
        self.closed = False
        self.keep = False  # o `on_close` pediu `keep_open()`
        self.quitting = False  # `quit_app()`: fechar vale mesmo com `keep_open()`
        self.lock = threading.RLock()
        self.jobs: queue.Queue[Any] = queue.Queue()
        self.executor = ThreadPoolExecutor(WORKERS, thread_name_prefix="ardor-bg")
        self.loop: asyncio.AbstractEventLoop | None = None
        self.started = False
        self.items: dict[int, _ItemLink] = {}  # handlers async de item de lista em andamento, por rascunho
        self.pending = 0  # tarefas fora da fila (background, async, diálogos); o Tester espera chegar a zero
        self._pending_lock = threading.Lock()
        self.worker = threading.Thread(target=self._work, name="ardor-worker", daemon=True)
        self.worker.start()

    @property
    def tree(self) -> Node | None:
        """A árvore montada na janela principal."""
        return self.screens[MAIN].tree

    @property
    def screen(self) -> Screen:
        """A janela de onde veio o evento atual (a principal, se ela já fechou)."""
        return self.screens.get(self.origin) or self.screens[MAIN]

    # ------------------------------------------------------------ chamados pelos transportes (qualquer thread)

    def submit(self, fn: Callable[..., Any], *args: Any) -> Future[Any]:
        future: Future[Any] = Future()
        self.jobs.put((future, fn, args))
        return future

    def ready(self, window: str = MAIN) -> None:
        self.submit(self._mount, window)

    def event(self, node_id: int | str, name: str, data: Any = None, window: str = MAIN) -> None:
        self.submit(self._event, node_id, name, data, window)

    def drop(self, node_id: int | str, paths: list[str], window: str = MAIN) -> None:
        """Arquivos soltos numa área (só o transporte nativo sabe o caminho; a página nunca manda `drop`)."""
        self.submit(self._drop, node_id, paths, window)

    def window_closed(self, name: str) -> None:
        """A janela `name` fechou (pelo X da moldura, ou por `close_window`): sai da lista e as views rodam de novo."""
        self.submit(self._forget_window, name)

    def rows(self, node_id: int, start: int, end: int) -> dict[str, Any]:
        with self.lock:  # os ids não se repetem entre janelas: basta achar o nó em qualquer uma
            node = next((s.data_nodes[node_id] for s in self.screens.values() if node_id in s.data_nodes), None)
            if node is None or not hasattr(node, "slice_rows"):
                return {"rows": [], "count": 0}
            return node.slice_rows(start, end)  # ty: ignore[not-callable]

    def apply_handler(self, fn: Callable[..., Any], data: Any = UNSET, value: Any = UNSET) -> None:
        """Roda um handler fora de um evento da página (menu nativo, timer). Chamar pela fila: `submit`."""
        self._apply(Callback(fn, value), data)

    def close(self) -> bool:
        """Roda `on_close` pela fila e espera terminar. Os transportes chamam ao fechar a janela; devolver False
        (o handler chamou `keep_open()`) cancela o fechamento, e `on_close` roda de novo na próxima tentativa."""
        if self.closed or self.app.on_close is None:
            return True
        self.keep = False
        self.submit(self.apply_handler, self.app.on_close).result()
        if self.keep and not self.quitting:
            return False
        self.closed = True
        return True

    def quit(self) -> None:
        """Fecha a app de verdade: o `keep_open()` do `on_close` não vale."""
        self.quitting = True
        self.transport.close()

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
            self.origin = MAIN
            try:
                with self.lock:
                    result = fn(*args)
            except Exception as exc:  # um erro não pode parar a fila
                self._report(exc)
                future.set_exception(exc)
            else:
                future.set_result(result)

    def _show(self, screen: Screen, tree: Node) -> None:
        screen.tree = tree
        config = self.app.page_config(self.theme) | {"title": screen.title}
        screen.transport.send({"op": "mount", "tree": tree.to_json(), **config})

    def reload(self, app: App[Any], state: State, *, restarted: bool) -> bool:
        """Troca a app (e o estado) por uma recarregada e remonta as janelas. Se a view nova quebra, tudo volta."""
        main = self.screens[MAIN]
        before = (self.app, self.state, self.page, self.history, main.view, main.tree, main.lazy_cache)
        self.app, self.state, main.view, main.tree, main.lazy_cache = app, state, app.view, None, {}
        main.title = app.title
        if restarted or self.page not in app.pages:
            self.page, self.history = app.start, []
            self.undone.clear()
        tree = self._render_tree(main)
        if tree is None:  # o erro da view já foi para a tela
            self.app, self.state, self.page, self.history, main.view, main.tree, main.lazy_cache = before
            return False
        self._show(main, tree)
        for screen in [s for s in self.screens.values() if s is not main]:
            if screen.name not in app.windows:
                self.close_window(screen.name)  # a janela saiu de App(windows=...)
                continue
            screen.view, screen.tree, screen.lazy_cache = app.windows[screen.name], None, {}
            if (other := self._render_tree(screen)) is not None:
                self._show(screen, other)
        if restarted and app.on_start is not None:
            self._apply(Callback(app.on_start), UNSET)
        return True

    def notify(self, text: str, description: str | None = None, tone: str = "default") -> None:
        """Um toast que não vem de um handler (avisos da própria lib)."""
        toast = {"text": text, "tone": tone, "description": description, "duration": 8 if tone == "destructive" else 3}
        self.transport.send({"op": "patch", "patches": [["toast", toast]]})

    def _mount(self, window: str = MAIN) -> None:
        screen = self.screens.get(window)
        if screen is None:
            return  # a janela fechou antes de a página ficar pronta
        screen.tree, screen.lazy_cache = None, {}
        tree = self._render_tree(screen)
        if tree is None:
            return
        self._show(screen, tree)
        if window == MAIN and not self.started:
            self.started = True
            if self.app.on_start is not None:
                self._apply(Callback(self.app.on_start), UNSET)

    def _drop(self, node_id: int | str, paths: list[str], window: str = MAIN) -> None:
        screen = self.screens.get(window)
        callback = screen.handlers.get(node_id, {}).get("drop") if screen else None
        if callback is not None:
            self.origin = window
            self._apply(callback, list(paths))

    def _event(self, node_id: int | str, name: str, data: Any, window: str = MAIN) -> None:
        screen = self.screens.get(window)
        if name == "drop" or screen is None:
            return  # a página só diz o que o navegador sabe; o caminho de arquivo vem do transporte, por `drop()`
        self.origin = window
        if node_id == "app":
            if name == "nav" and data in (BACK, FORWARD):  # botões de voltar e avançar do mouse
                self.go(data)
                return
            callback = self.app.keys.get(data) if name == "key" else None
            if callback is not None:
                self._apply(Callback(callback), UNSET)
            return
        callback = screen.handlers.get(node_id, {}).get(name)
        if callback is None:
            return
        node = screen.data_nodes.get(node_id) if isinstance(node_id, int) else None
        if node is not None:
            data = node.transform_event(name, data)
        if isinstance(node_id, str):
            screen.handlers.pop(node_id, None)  # diálogos respondem uma vez só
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
            if any(isinstance(step, int) for step in path):
                items = read_path(draft, path[:-1])
                self.items[id(draft)] = _ItemLink(path, target, read_path(draft, path), len(items))
            else:
                _attach(draft, path, target)  # o sub-estado fica no rascunho raiz: cada await grava ali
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
        # os patches saem antes das ações: uma ação que também manda patches (navigate, open_window) parte da
        # árvore já enviada, e uma ação que falha não deixa a tela atrás do estado
        changed = new_state != self.state
        self.state = new_state
        self.origin = effects.window
        self._refresh(effects.patches, render=changed)
        for action in effects.actions:
            action(self)

    def _refresh(self, effect_patches: Sequence[list[Any]] = (), *, render: bool = True) -> None:
        """Remonta a view de cada janela montada e manda a cada uma o que mudou; os efeitos, à janela do evento."""
        target = self.screen
        for screen in list(self.screens.values()):
            patches = self._rerender(screen) if render and screen.tree is not None else []
            if screen is target:
                patches.extend(effect_patches)
            if patches:
                screen.transport.send({"op": "patch", "patches": patches})

    # ------------------------------------------------------------ montar e comparar

    def _effects(self, window: str | None = None) -> Effects:
        window = window or self.origin
        return Effects(pages=tuple(self.app.pages), page=self.page, window=window, windows=frozenset(self.screens))

    def _build(self, screen: Screen) -> tuple[Node, Any]:
        route = _route.set((self.page, self.app.pages[self.page]) if self.page is not None else None)
        frame = _frame.set(Frame(screen.name, screen.title, screen.frameless, frozenset(self.screens)))
        try:
            return build(screen.view, self.state, screen.lazy_cache, screen.tables)
        finally:
            _frame.reset(frame)
            _route.reset(route)

    def go(self, page: str | int) -> None:
        """Troca de página (`navigate`): lembra a anterior para o `-1` e manda só o que mudou na tela."""
        if page in (BACK, FORWARD):
            source, sink = (self.history, self.undone) if page == BACK else (self.undone, self.history)
            if not source:
                return
            target = source.pop()
            if self.page is not None:
                sink.append(self.page)
        elif page == self.page:
            return
        else:
            target = str(page)
            if target not in self.app.pages:
                raise ValueError(f"navigate({page!r}): página desconhecida ({', '.join(self.app.pages)})")
            if self.page is not None:
                self.history.append(self.page)
            self.undone.clear()
        self.page = target
        self._refresh()

    def _render_tree(self, screen: Screen) -> Node | None:
        try:
            tree, builder = self._build(screen)
        except Exception as exc:
            self._report(exc)  # a tela anterior continua
            return None
        screen.lazy_cache, screen.tables, screen.rows_kept = builder.lazy_next, builder.tables_next, builder.rows_kept
        if screen.tree is None:
            self._assign_all(tree)
        self._index(screen, tree)
        return tree

    def _assign_all(self, tree: Node) -> None:
        for node in iter_nodes(tree):
            node.id = next(self.ids)

    def _rerender(self, screen: Screen) -> list[list[Any]]:
        old = screen.tree
        try:
            tree, builder = self._build(screen)
        except Exception as exc:
            self._report(exc)
            return []
        patches: list[list[Any]] = []
        if old is None:
            self._assign_all(tree)
        else:
            diff(old, tree, self.ids, patches)
        screen.lazy_cache, screen.tables, screen.rows_kept = builder.lazy_next, builder.tables_next, builder.rows_kept
        screen.tree = tree
        self._index(screen, tree)
        return patches

    def _index(self, screen: Screen, tree: Node) -> None:
        screen.handlers = {k: v for k, v in screen.handlers.items() if isinstance(k, str)}  # os diálogos ficam
        screen.data_nodes = {}
        for node in iter_nodes(tree):
            if node.events:
                screen.handlers[node.id] = node.events
            if node.data is not None:
                screen.data_nodes[node.id] = node

    # ------------------------------------------------------------ várias janelas

    def open_window(self, name: str, title: str, size: tuple[int, int], frameless: bool) -> None:
        """`open_window`: cria a janela pelo transporte; ela monta quando a página dela chamar `ready`."""
        if name in self.screens:
            self.screens[name].transport.window("focus", None)
            return
        view = self.app.windows.get(name)
        if view is None:
            known = ", ".join(self.app.windows) or "a app não tem windows="
            raise ValueError(f"open_window({name!r}): janela desconhecida ({known})")
        options = {"title": title, "size": size, "frameless": frameless, "theme": self.theme}
        transport = self.transport.open_window(self, name, options)
        self.screens[name] = Screen(name, view, transport, title, frameless and transport.native)
        self._refresh()  # `window_open(name)` mudou nas outras janelas

    def close_window(self, name: str) -> None:
        """`close_window`: fechar a principal fecha a app (e as outras janelas com ela)."""
        if name == MAIN:
            self.quit()
            return
        screen = self.screens.get(name)
        if screen is not None:
            screen.transport.close()
            self._forget_window(name)

    def close_windows(self) -> None:
        """Fecha as janelas extras (a principal fechou). Chamado pelo transporte, de qualquer thread."""
        self.submit(self._close_extras)

    def _close_extras(self) -> None:
        for name in [n for n in self.screens if n != MAIN]:
            self.close_window(name)

    def _forget_window(self, name: str) -> None:
        if name != MAIN and self.screens.pop(name, None) is not None:
            self._refresh()

    # ------------------------------------------------------------ async

    def _start_async(self, coro: Coroutine[Any, Any, Any], draft: State) -> None:
        if self.loop is None:
            self.loop = asyncio.new_event_loop()
            threading.Thread(target=self.loop.run_forever, name="ardor-async", daemon=True).start()
        self._track(1)
        future = asyncio.run_coroutine_threadsafe(self._drive(coro, draft, self.origin), self.loop)
        future.add_done_callback(lambda _: self._track(-1))

    def _call_in_worker(self, fn: Callable[..., Any], *args: Any) -> Any:
        """Roda na thread da fila e espera (do loop async): mantém um evento por vez."""
        return self.submit(fn, *args).result()

    async def _drive(self, coro: Coroutine[Any, Any, Any], draft: State, window: str) -> None:
        try:
            await _Steps(self, coro, draft, window)
        except Exception as exc:
            coro.close()
            self._call_in_worker(self._report, exc)
        finally:
            self.items.pop(id(draft), None)

    def _commit_draft(self, draft: State, effects: Effects) -> None:
        if link := self.items.get(id(draft)):
            link.last = link.target.snapshot()
            write_path(draft, link.path, link.last)
        self._commit(draft.snapshot(), effects)

    def _rebase(self, draft: State) -> None:
        """Depois do await, o rascunho passa a refletir o estado atual (outros eventos podem ter mudado algo)."""
        _rebase_into(draft, self.state)
        if link := self.items.get(id(draft)):
            link.follow(draft)

    # ------------------------------------------------------------ efeitos que precisam da sessão

    def set_theme(self, mode: str) -> None:
        """O tema vale para todas as janelas."""
        self.theme = mode
        for screen in list(self.screens.values()):
            screen.transport.send({"op": "patch", "patches": [["theme", mode]]})

    def open_dialog(self, kind: str, props: dict[str, Any], answers: dict[str, tuple[Any, Any]]) -> None:
        dialog_id = f"dialog-{next(self.dialogs)}"
        screen = self.screen
        screen.handlers[dialog_id] = {name: Callback(fn, value) for name, (fn, value) in answers.items()}
        screen.transport.send({"op": "patch", "patches": [["dialog", {"id": dialog_id, "kind": kind, **props}]]})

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
        transport = self.screen.transport  # o diálogo abre sobre a janela do evento

        def ask() -> None:
            try:
                result = transport.file_dialog(kind, options)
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
        text = f"{type(exc).__name__}: {exc}" if self.app.dev else "Something went wrong"
        self.screen.transport.send(
            {"op": "patch", "patches": [["toast", {"text": text, "tone": "destructive", "duration": 8}]]}
        )


class _Steps:
    """Roda a corrotina do handler dentro de uma Task do asyncio e grava o estado a cada `await`.

    Repassa cada `yield` da corrotina para a Task (futures, sleep e cancelamento funcionam como sempre); antes de
    repassar, grava o rascunho e mostra na tela; quando volta, o rascunho passa a refletir o estado atual.
    """

    def __init__(self, session: Session, coro: Coroutine[Any, Any, Any], draft: State, window: str) -> None:
        self.session, self.coro, self.draft, self.window = session, coro, draft, window

    def __await__(self) -> Generator[Any, Any]:
        session, draft = self.session, self.draft
        value: Any = None
        error: BaseException | None = None
        while True:
            effects = session._effects(self.window)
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
