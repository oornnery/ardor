"""Efeitos: funções soltas chamadas de dentro de um handler (`toast("Salvo")`).

Durante um handler, a sessão guarda numa ContextVar a lista de efeitos daquele evento. Os efeitos de tela
(toast, dialog, tema) saem no mesmo lote dos patches; as ações (thread, timer, diálogo de arquivo) rodam
depois que o estado foi gravado. Se o handler der erro, tudo isso é descartado junto com o rascunho.

Com várias janelas (`open_window`), os efeitos de tela (toast, diálogos, copy, focus, scroll, set_title, window)
vão para a janela de onde veio o evento; o tema vale para todas.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable, Hashable, Sequence
from contextvars import ContextVar
from dataclasses import dataclass, field
from itertools import count
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from .tree import UNSET, current_builder

if TYPE_CHECKING:
    from .session import Session

type Handler = Callable[..., Any]
type Tone = Literal["default", "success", "warning", "destructive", "info"]
MAIN = "main"  # o nome da janela principal


@dataclass
class Effects:
    """O que um handler pediu: patches de tela e ações para depois de gravar o estado."""

    patches: list[list[Any]] = field(default_factory=list)
    actions: list[Callable[[Session], None]] = field(default_factory=list)
    pages: tuple[str, ...] = ()  # as páginas da app, para `navigate` recusar um nome desconhecido na hora
    page: str | None = None  # a página no começo do handler, para `current_page()`
    window: str = MAIN  # a janela de onde veio o evento: os efeitos de tela vão para ela
    windows: frozenset[str] = frozenset({MAIN})  # as janelas abertas no começo do handler, para `window_open()`


@dataclass(frozen=True)
class Frame:
    """A janela cuja view está sendo montada: nome, título, se é sem moldura e quais janelas estão abertas."""

    name: str
    title: str
    frameless: bool
    windows: frozenset[str]


_current: ContextVar[Effects] = ContextVar("ardor_effects")
_route: ContextVar[tuple[str, Handler] | None] = ContextVar("ardor_route", default=None)  # (nome, view) da página atual
_frame: ContextVar[Frame | None] = ContextVar("ardor_frame", default=None)
BACK = -1
FORWARD = 1
_task_ids = count(1)
_URL = re.compile(r"^[a-z][a-z0-9+.-]*://", re.IGNORECASE)


def _sink(name: str) -> Effects:
    sink = _current.get(None)
    if sink is None:
        raise RuntimeError(f"{name}() só funciona dentro de um handler (um método do State ou um callback)")
    return sink


# ---------------------------------------------------------------- tela


def toast(text: str, *, tone: Tone = "default", description: str | None = None, duration: float = 4.0) -> None:
    """Aviso temporário no canto da janela."""
    _sink("toast").patches.append(
        ["toast", {"text": text, "tone": tone, "description": description, "duration": duration}]
    )


def set_theme(mode: Literal["light", "dark", "system"]) -> None:
    """Claro, escuro ou o do sistema (que muda junto quando o sistema troca)."""
    _sink("set_theme").actions.append(lambda session: session.set_theme(mode))


def copy(text: str) -> None:
    """Copia para a área de transferência."""
    _sink("copy").patches.append(["copy", text])


def focus(key: str | int) -> None:
    """Põe o foco no componente com essa `key=`."""
    _sink("focus").patches.append(["focus", key])


def scroll_to(key: str | int) -> None:
    """Rola até o componente com essa `key=`."""
    _sink("scroll_to").patches.append(["scroll", key])


# ---------------------------------------------------------------- páginas


def navigate(page: str | int) -> None:
    """Troca de página (`App(pages=...)`): `navigate("orders")`; `navigate(-1)` volta e `navigate(1)` refaz."""
    sink = _sink("navigate")
    if page not in (BACK, FORWARD) and page not in sink.pages:
        known = ", ".join(sink.pages) or "a app não tem pages="
        raise ValueError(f"navigate({page!r}): página desconhecida ({known})")
    sink.actions.append(lambda session: session.go(page))


def go(state: Any, page: str | int) -> None:
    """Handler interno do `to=` dos componentes de navegação (`NavItem(to="orders")`)."""
    navigate(page)


def current_page() -> str:
    """Nome da página atual, na view ou num handler de uma app com `pages=`. Num handler, é a página de antes
    de um `navigate` feito nele."""
    route = _route.get()
    if route is not None:
        return route[0]
    sink = _current.get(None)
    if sink is None or sink.page is None:
        raise RuntimeError("current_page() só funciona numa App com pages=")
    return sink.page


def is_current(to: str | None) -> bool:
    """`to` é a página atual? (o `active` automático dos itens com `to=`)."""
    return to is not None and current_page() == to


def Outlet() -> Any:  # noqa: N802 - é usado como um componente
    """O lugar da página atual dentro do `layout` de `App(pages=..., layout=...)`: `yield Outlet()`."""
    route = _route.get()
    if route is None:
        raise RuntimeError("Outlet() só funciona no layout de uma App com pages=")
    return route[1](current_builder().state)


# ---------------------------------------------------------------- perguntas prontas


def confirm(
    message: str,
    on_yes: Handler,
    *,
    value: Any = UNSET,
    on_no: Handler | None = None,
    title: str | None = None,
    yes: str = "Confirmar",
    no: str = "Cancelar",
    destructive: bool = False,
) -> None:
    """Pergunta sim/não. A resposta chama `on_yes` (ou `on_no`) como um handler comum, com `value=`."""
    _sink("confirm").actions.append(
        lambda session: session.open_dialog(
            "confirm",
            {"title": title, "message": message, "yes": yes, "no": no, "destructive": destructive},
            {"yes": (on_yes, value), "no": (on_no, value)},
        )
    )


def prompt(
    message: str,
    on_submit: Handler,
    *,
    value: Any = UNSET,
    title: str | None = None,
    initial: str = "",
    placeholder: str = "",
    ok: str = "OK",
    cancel: str = "Cancelar",
) -> None:
    """Pede um texto. `on_submit(state, texto)`; com `value=`, `on_submit(state, value, texto)`."""
    _sink("prompt").actions.append(
        lambda session: session.open_dialog(
            "prompt",
            {
                "title": title,
                "message": message,
                "initial": initial,
                "placeholder": placeholder,
                "yes": ok,
                "no": cancel,
            },
            {"yes": (on_submit, value), "no": (None, UNSET)},
        )
    )


def choose(
    message: str,
    options: Sequence[str],
    on_pick: Handler,
    *,
    value: Any = UNSET,
    title: str | None = None,
    cancel: str = "Cancelar",
) -> None:
    """Pede uma opção da lista. `on_pick(state, opção)`; com `value=`, `on_pick(state, value, opção)`. Esc cancela."""
    _sink("choose").actions.append(
        lambda session: session.open_dialog(
            "choose",
            {"title": title, "message": message, "options": list(options), "no": cancel},
            {"yes": (on_pick, value), "no": (None, UNSET)},
        )
    )


def alert(message: str, *, title: str | None = None, ok: str = "OK") -> None:
    """Aviso que precisa de um clique para fechar."""
    _sink("alert").actions.append(
        lambda session: session.open_dialog("alert", {"title": title, "message": message, "yes": ok}, {})
    )


# ---------------------------------------------------------------- trabalho fora do handler


def background(
    fn: Callable[..., Any],
    *args: Any,
    on_done: Handler | None = None,
    on_error: Handler | None = None,
    on_progress: Handler | None = None,
    key: Hashable | None = None,
) -> Hashable:
    """Roda `fn(*args)` numa thread. O resultado volta em `on_done(state, resultado)`.

    Se `fn` for um gerador, cada `yield` chega em `on_progress(state, valor)` e o `return` em `on_done`.
    Um erro chega em `on_error(state, exceção)`; sem ele, aparece como erro da app.

    Devolve a chave da tarefa (a `key=` dada, ou um número) para `cancel(chave)`. Reusar a chave troca a tarefa.
    """
    key = next(_task_ids) if key is None else key
    _sink("background").actions.append(
        lambda session: session.run_background(fn, args, on_done, on_error, on_progress, key)
    )
    return key


def cancel(key: Hashable) -> None:
    """Cancela a tarefa de `background`. Na fila, ela nem começa. Rodando, uma thread não pode ser morta:
    ela termina sozinha, mas o resultado, o erro e o progresso são descartados (`on_done` não roda);
    um gerador para no próximo `yield`."""
    _sink("cancel").actions.append(lambda session: session.cancel_task(key))


def every(seconds: float, handler: Handler) -> None:
    """Chama `handler(state)` a cada `seconds`. Chamar de novo com o mesmo handler troca o intervalo."""
    _sink("every").actions.append(lambda session: session.set_timer(handler, seconds))


def stop_every(handler: Handler) -> None:
    """Para o timer desse handler."""
    _sink("stop_every").actions.append(lambda session: session.set_timer(handler, None))


# ---------------------------------------------------------------- janela e sistema


def open_file(on_pick: Handler, *, types: tuple[str, ...] = (), multiple: bool = False) -> None:
    """Diálogo nativo de abrir. `on_pick(state, caminhos)` recebe uma tupla de caminhos."""
    _sink("open_file").actions.append(
        lambda session: session.file_dialog("open", on_pick, {"file_types": types, "allow_multiple": multiple})
    )


def deliver(on_pick: Handler, value: Any) -> None:
    """Chama `on_pick(state, value)` logo depois deste handler, como se viesse de um diálogo (acha o sub-estado)."""

    def later(session: Session) -> None:
        session.submit(session.apply_handler, on_pick, value)

    _sink("deliver").actions.append(later)


def save_file(on_pick: Handler, *, name: str = "", types: tuple[str, ...] = ()) -> None:
    """Diálogo nativo de salvar. `on_pick(state, caminho)`."""
    _sink("save_file").actions.append(
        lambda session: session.file_dialog("save", on_pick, {"save_filename": name, "file_types": types})
    )


def pick_folder(on_pick: Handler) -> None:
    """Diálogo nativo de escolher pasta. `on_pick(state, caminho)`."""
    _sink("pick_folder").actions.append(lambda session: session.file_dialog("folder", on_pick, {}))


def set_title(title: str) -> None:
    """Troca o título da janela de onde veio o evento."""
    _sink("set_title").actions.append(lambda session: session.screen.transport.window("set_title", title))


def window(
    action: Literal["minimize", "maximize", "restore", "toggle_maximize", "focus", "fullscreen", "on_top", "off_top"],
) -> None:
    """Controla a janela de onde veio o evento (só no modo nativo)."""
    _sink("window").actions.append(lambda session: session.screen.transport.window(action, None))


def focus_window() -> None:
    """Traz a janela de onde veio o evento para a frente (sai de minimizada). Só no modo nativo."""
    window("focus")


def keep_open() -> None:
    """Dentro do `on_close` da `App`: cancela o fechamento da janela (para minimizar ou esconder em vez de fechar).
    `quit_app()` e `close_window()` da principal fecham de verdade, sem passar por aqui."""
    _sink("keep_open").actions.append(lambda session: setattr(session, "keep", True))


def _existing(name: str, path: str | os.PathLike[str]) -> str:
    text = os.fspath(path)
    if _URL.match(text):
        raise ValueError(f"{name}({text!r}): é uma URL; só caminho de arquivo ou pasta")
    resolved = Path(text).expanduser().resolve()
    if not resolved.exists():
        raise ValueError(f"{name}({text!r}): o caminho não existe")
    return str(resolved)


def open_path(path: str | os.PathLike[str]) -> None:
    """Abre o arquivo ou a pasta com o app padrão do sistema. O caminho precisa existir; URL não vale.
    No `--web` e no `Tester` nada é aberto (o `Tester` guarda o pedido em `opened`)."""
    target = _existing("open_path", path)
    _sink("open_path").actions.append(lambda session: session.screen.transport.open_path(target, reveal=False))


def reveal_path(path: str | os.PathLike[str]) -> None:
    """Mostra o arquivo ou a pasta no gerenciador de arquivos do sistema (no Linux, abre a pasta que o contém).
    Mesmas regras do `open_path`."""
    target = _existing("reveal_path", path)
    _sink("reveal_path").actions.append(lambda session: session.screen.transport.open_path(target, reveal=True))


def open_window(
    name: str, *, title: str | None = None, size: tuple[int, int] = (800, 600), frameless: bool = False
) -> None:
    """Abre a janela `name` de `App(windows={...})`, com o mesmo estado da principal. Se já está aberta, vem
    para a frente. `frameless=True` tira a moldura do sistema (ponha uma `TitleBar` na view). Só no app nativo."""
    _sink("open_window").actions.append(lambda session: session.open_window(name, title or name, size, frameless))


def close_window(name: str | None = None) -> None:
    """Fecha a janela `name`; sem nome, a janela de onde veio o evento. Fechar a principal fecha a app."""
    sink = _sink("close_window")
    target = name or sink.window
    sink.actions.append(lambda session: session.close_window(target))


def window_open(name: str) -> bool:
    """A janela `name` está aberta? Vale na view e nos handlers (`"main"` é a principal, sempre aberta).
    Fechar uma janela pelo X da moldura também conta: a view roda de novo."""
    frame = _frame.get()
    if frame is not None:
        return name in frame.windows
    sink = _current.get(None)
    if sink is None:
        raise RuntimeError("window_open() só funciona numa view ou num handler")
    return name in sink.windows


def quit_app() -> None:
    """Fecha a app."""
    _sink("quit_app").actions.append(lambda session: session.quit())
