"""`Tester`: roda a app inteira sem janela, clica, digita e confere o estado e o que iria para a tela.

```python
t = Tester(App(Dash(), view))
t.click("Adicionar")              # pelo texto ou pela key=
t.type("name", "srv-01")          # muda o valor de um Input com key="name"
assert t.state.hosts[-1].name == "srv-01"
assert t.toasts == ["Salvo"]
t.click("Inspetor")               # um handler que chama open_window("inspector")
t.window("inspector").texts()     # a mesma app vista pela outra janela
```
"""

from __future__ import annotations

import copy
import time
from collections.abc import Callable
from typing import Any, cast

from .app import App
from .effects import MAIN
from .session import Session
from .state import State
from .tree import Node, iter_nodes

SETTLE_STEP_S = 0.01
SETTLE_LIMIT_S = 5.0


class FakeTransport:
    """Guarda as mensagens em vez de mandar a um navegador. Faz de conta que é a janela nativa (`native`)."""

    native = True

    def __init__(self, on_close: Callable[[], None] | None = None) -> None:
        self.messages: list[dict[str, Any]] = []
        self.closed = False
        self.file_answers: list[Any] = []
        self.on_close = on_close  # janela extra: avisa a sessão, como o evento `closed` do pywebview

    def send(self, message: dict[str, Any]) -> None:
        self.messages.append(message)

    def window(self, action: str, arg: Any) -> None:
        self.messages.append({"op": "window", "action": action, "arg": arg})

    def file_dialog(self, kind: str, options: dict[str, Any]) -> Any:
        return self.file_answers.pop(0) if self.file_answers else None

    def open_path(self, path: str, *, reveal: bool) -> None:
        self.messages.append({"op": "open_path", "path": path, "reveal": reveal})

    def open_window(self, session: Session, name: str, options: dict[str, Any]) -> FakeTransport:
        """Outra janela falsa; a "página" dela fica pronta na hora, como a da janela nativa faria."""
        self.messages.append({"op": "open_window", "name": name, **options})
        session.ready(name)
        return FakeTransport(on_close=lambda: session.window_closed(name))

    def close(self) -> None:
        self.closed = True
        if self.on_close is not None:
            self.on_close()


class Tester[S: State]:
    __test__ = False  # o nome começa com "Test", mas não é uma classe de teste do pytest

    def __init__(self, app: App[S]) -> None:
        self.transport = FakeTransport()
        self.session = Session(app, self.transport)
        self.name = MAIN  # a janela que este Tester lê e onde dispara os eventos
        self.session.ready()
        self.settle()

    def window(self, name: str) -> Tester[S]:
        """A mesma app vista por outra janela aberta (`open_window`): `find`, `click`, `texts`, `toasts` dela.
        `close()` nele fecha a janela como o X da moldura."""
        screen = self.session.screens.get(name)
        if screen is None:
            raise LookupError(f"a janela {name!r} não está aberta (abertas: {', '.join(self.session.screens)})")
        other = copy.copy(self)
        other.name, other.transport = name, cast("FakeTransport", screen.transport)
        return other

    @property
    def windows(self) -> list[str]:
        """As janelas abertas, a principal primeiro."""
        return list(self.session.screens)

    # ------------------------------------------------------------ leitura

    @property
    def state(self) -> S:
        return cast("S", self.session.state)

    @property
    def page(self) -> str | None:
        """A página atual (`App(pages=...)`); `None` numa app com `view=`."""
        return self.session.page

    @property
    def tree(self) -> Node:
        screen = self.session.screens.get(self.name)
        if screen is None or screen.tree is None:
            raise RuntimeError(f"a view da janela {self.name!r} não montou (ou a janela fechou); veja o log")
        return screen.tree

    @property
    def patches(self) -> list[list[Any]]:
        return [p for m in self.transport.messages if m["op"] == "patch" for p in m["patches"]]

    @property
    def toasts(self) -> list[str]:
        return [p[1]["text"] for p in self.patches if p[0] == "toast"]

    @property
    def opened(self) -> list[tuple[str, str]]:
        """O que `open_path`/`reveal_path` pediram, como `("open" | "reveal", caminho)`; nada é aberto de verdade."""
        asked = [m for m in self.transport.messages if m["op"] == "open_path"]
        return [("reveal" if m["reveal"] else "open", m["path"]) for m in asked]

    @property
    def dialogs(self) -> list[dict[str, Any]]:
        return [p[1] for p in self.patches if p[0] == "dialog"]

    def find(self, target: str | int) -> Node:
        """O nó com essa `key=`, ou o primeiro cujo texto (ou rótulo) é exatamente esse."""
        nodes = list(iter_nodes(self.tree))
        for node in reversed(nodes):  # iter_nodes vai do fim para o começo; reversed dá a ordem da tela
            if node.key == target:
                return node
        for node in reversed(nodes):
            if target in (node.props.get("text"), node.props.get("label"), node.props.get("title")):
                return node
        raise LookupError(f"nenhum componente com key ou texto {target!r}")

    def texts(self) -> list[str]:
        """Todos os textos da tela, na ordem."""
        return [n.props["text"] for n in reversed(list(iter_nodes(self.tree))) if isinstance(n.props.get("text"), str)]

    # ------------------------------------------------------------ ações

    def send(self, target: str | int | Node, name: str, data: Any = None) -> None:
        node = target if isinstance(target, Node) else self.find(target)
        if name not in node.events:
            raise LookupError(f"{node!r} não tem o evento {name!r} (tem: {sorted(node.events)})")
        self.session.event(node.id, name, data, self.name)
        self.settle()

    def click(self, target: str | int) -> None:
        self.send(target, "click")

    def type(self, target: str | int, text: str) -> None:
        self.send(target, "change", text)

    def change(self, target: str | int, value: Any) -> None:
        self.send(target, "change", value)

    def drop(self, target: str | int, paths: list[str]) -> None:
        """Solta arquivos numa área `FileDrop` (o que o transporte nativo faz com o caminho real)."""
        node = self.find(target)
        self.session.drop(node.id, paths, self.name)
        self.settle()

    def navigate(self, page: str | int) -> None:
        """Vai para uma página (`-1` volta); página desconhecida dá erro, como no `navigate` do handler."""
        self.session.submit(self.session.go, page).result()
        self.settle()

    def answer(self, reply: str = "yes", data: Any = None) -> None:
        """Responde o último diálogo (`confirm`, `prompt`, `choose`): "yes" ou "no"; `data` é o texto ou a opção."""
        dialog = self.dialogs[-1]
        self.session.event(dialog["id"], reply, data, self.name)
        self.settle()

    def press(self, combo: str) -> None:
        self.session.event("app", "key", combo, self.name)
        self.settle()

    def settle(self) -> None:
        """Espera a fila de eventos e as tarefas em segundo plano (background, async) terminarem."""
        deadline = time.monotonic() + SETTLE_LIMIT_S
        while time.monotonic() < deadline:
            self.session.drain()
            if not self.session.pending and self.session.jobs.empty():
                return
            time.sleep(SETTLE_STEP_S)
        raise TimeoutError(f"a app não sossegou em {SETTLE_LIMIT_S:.0f} s (tarefas pendentes: {self.session.pending})")

    def try_close(self) -> bool:
        """Pede para fechar a janela como o X: `False` se o `on_close` chamou `keep_open()` (a app segue aberta)."""
        kept = self.session.close()
        self.settle()
        return kept

    def close(self) -> None:
        """Encerra a app; num Tester de outra janela (`window(nome)`), fecha só ela, como o X da moldura."""
        if self.name != MAIN:
            self.transport.close()
            self.settle()
            return
        self.session.stop()
