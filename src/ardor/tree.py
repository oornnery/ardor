"""A árvore de nós, a montagem da view e o diff que vira patches.

Uma view é uma função do estado que faz `yield` dos nós (ou devolve um). `with Row():` põe dentro da linha o
que for produzido no bloco. A cada mudança a view roda inteira; `diff` compara com a árvore anterior (casando
filhos pela `key`, ou pela posição) e devolve só os patches do que mudou.
"""

from __future__ import annotations

import inspect
from collections.abc import Callable, Iterable, Iterator
from contextvars import ContextVar
from dataclasses import dataclass
from itertools import count
from typing import Any, ClassVar, Self

from .state import Field, FieldRef, State, find_path, read_path, write_path

UNSET: Any = type("Unset", (), {"__repr__": lambda self: "UNSET"})()


@dataclass(frozen=True, slots=True)
class Callback:
    """Um handler e o `value=` que substitui o valor do evento (para ações por item, sem lambda)."""

    fn: Callable[..., Any]
    value: Any = UNSET
    clean: Callable[[Any], Any] | None = None  # valida o dado da página antes de o handler do usuário vê-lo


class Node:
    """Um nó da árvore. Subclasses definem `kind` (o nome do componente no renderizador)."""

    kind: ClassVar[str] = "box"

    __slots__ = ("_entered", "children", "data", "events", "id", "key", "props")

    def __init__(self, *children: Any, key: str | int | None = None, **props: Any) -> None:
        self.props: dict[str, Any] = {k: v for k, v in props.items() if v is not None}
        self.children: list[Node] = [coerce(c) for c in children if c is not None]
        self.events: dict[str, Callback] = {}
        self.key = key
        self.id = 0
        self.data: Any = None  # o que fica no Python e não vai ao JS (as linhas de uma tabela)
        self._entered = False

    def on(
        self, name: str, fn: Callable[..., Any] | None, value: Any = UNSET, *, clean: Callable[[Any], Any] | None = None
    ) -> Self:
        """Liga um evento a um handler. `fn=None` não liga nada (fica fácil repassar argumentos opcionais).
        `clean` valida o dado que vem da página; o handler recebe o que ele devolver."""
        if fn is not None:
            self.events[name] = Callback(fn, value, clean)
        return self

    def __enter__(self) -> Self:
        builder = _builder.get(None)
        if builder is None:
            raise RuntimeError(f"`with {type(self).__name__}(...)` só funciona dentro de uma view")
        if self.children:
            raise TypeError(f"{type(self).__name__}: passe os filhos como argumentos ou pelo bloco `with`, não os dois")
        builder.add(self)
        builder.stack.append(self)
        self._entered = True
        return self

    def __exit__(self, *exc: object) -> None:
        builder = _builder.get(None)
        if builder is None:  # a view deu erro e o gerador está sendo fechado depois da montagem: nada a desfazer
            return
        builder.stack.pop()

    def transform_event(self, name: str, data: Any) -> Any:
        """Converte o dado de um evento antes do handler (a tabela troca o índice pela linha)."""
        return data

    def to_json(self) -> dict[str, Any]:
        node: dict[str, Any] = {"id": self.id, "t": self.kind, "p": self.props}
        if self.children:
            node["c"] = [c.to_json() for c in self.children]
        if self.events:
            node["on"] = sorted(self.events)
        if self.key is not None:
            node["k"] = self.key
        return node

    def __repr__(self) -> str:
        return f"<{type(self).__name__} #{self.id} {self.props}>"


class Text(Node):
    """Texto simples (`mono=True` para endereços e IDs). Também é o que uma `str` produzida pela view vira."""

    kind = "text"

    def __init__(
        self,
        text: Any = "",
        *,
        muted: bool | None = None,
        size: str | None = None,
        weight: str | None = None,
        truncate: bool | None = None,
        mono: bool | None = None,
        key: str | int | None = None,
        **props: Any,
    ) -> None:
        super().__init__(
            key=key, text=str(text), muted=muted, size=size, weight=weight, truncate=truncate, mono=mono, **props
        )


class Fragment(Node):
    """Vários nós sem caixa própria (`display: contents`): o resultado de um `lazy` que produz mais de um."""

    kind = "fragment"


class View(Node):
    """A raiz: uma coluna que ocupa a janela."""

    kind = "view"


def coerce(value: Any) -> Node:
    if isinstance(value, Node):
        return value
    if isinstance(value, (str, int, float)):
        return Text(value)
    if inspect.isgenerator(value):
        raise TypeError(
            "uma sub-view (gerador) foi passada como argumento; use o bloco: `with Column(): yield sub_view(s)`"
        )
    raise TypeError(f"a view produziu {type(value).__name__}; produza um componente ou um texto")


# ---------------------------------------------------------------- montagem


class Builder:
    """Roda a view e junta os nós. Existe só durante a montagem (via ContextVar)."""

    def __init__(self, state: State, lazy_cache: dict[Any, Node], tables: dict[int, int]) -> None:
        self.state = state
        self.stack: list[Node] = []
        self.lazy_prev = lazy_cache
        self.lazy_next: dict[Any, Node] = {}
        self.tables_prev = tables
        self.tables_next: dict[int, int] = {}
        self.rows_kept: list[Any] = []  # segura as linhas da montagem para o id delas não ser reaproveitado

    def add(self, node: Node) -> None:
        self.stack[-1].children.append(node)

    def run(self, view: Callable[..., Any], *args: Any) -> Node:
        root = View()
        self.stack.append(root)
        self.collect(view(*args))
        self.stack.pop()
        return root

    def collect(self, result: Any) -> None:
        if result is None:
            return
        if inspect.isgenerator(result):
            for item in result:
                if inspect.isgenerator(item) or isinstance(item, (list, tuple)):
                    self.collect(item)  # `yield sub_view(x)`: a sub-view entra no mesmo lugar
                elif item is not None:
                    self.add(coerce(item))
        elif isinstance(result, (list, tuple)):
            for item in result:
                self.collect(item)
        else:
            self.add(coerce(result))

    def table_version(self, rows: Any) -> int:
        """Versão das linhas de uma tabela: muda quando o objeto das linhas muda (o estado é imutável)."""
        key = id(rows)
        version = self.tables_prev.get(key) or self.tables_next.get(key) or next(_versions)
        self.tables_next[key] = version
        self.rows_kept.append(rows)
        return version


_builder: ContextVar[Builder] = ContextVar("ardor_builder")
_versions = count(1)


def current_builder() -> Builder:
    builder = _builder.get(None)
    if builder is None:
        raise RuntimeError("isto só funciona durante a montagem de uma view")
    return builder


def build(
    view: Callable[..., Any],
    state: State,
    lazy_cache: dict[Any, Node] | None = None,
    tables: dict[int, int] | None = None,
) -> tuple[Node, Builder]:
    builder = Builder(state, lazy_cache or {}, tables or {})
    token = _builder.set(builder)
    try:
        root = builder.run(view, state)
    finally:
        _builder.reset(token)
    _check_keys(root)
    return root, builder


def _check_keys(root: Node) -> None:
    """Duas `key=` iguais entre irmãos confundiriam o diff (um nó ficaria órfão na tela)."""
    for node in iter_nodes(root):
        keys = [c.key for c in node.children if c.key is not None]
        if len(keys) != len(set(keys)):
            repeated = next(k for k in keys if keys.count(k) > 1)
            raise ValueError(f"key={repeated!r} repetida dentro do mesmo {node.kind}; cada irmão precisa de uma única")


def lazy(fn: Callable[..., Any], *args: Any, key: str | int | None = None) -> Node:
    """Reaproveita a subárvore de `fn(*args)` da montagem anterior quando os argumentos são os mesmos.

    Os argumentos precisam ser comparáveis por hash (estados, tuplas, textos). O diff pula a subárvore inteira.
    """
    builder = current_builder()
    try:
        cache_key = (fn, args, key)
        hash(cache_key)
    except TypeError:
        cache_key = None
    if cache_key is not None and cache_key in builder.lazy_prev:
        node = builder.lazy_prev[cache_key]
    else:
        fragment = Fragment(key=key)
        builder.stack.append(fragment)
        builder.collect(fn(*args))
        builder.stack.pop()
        node = fragment.children[0] if len(fragment.children) == 1 and key is None else fragment
    if cache_key is not None:
        builder.lazy_next[cache_key] = node
    return node


# ---------------------------------------------------------------- ligação de controles ao estado


class Setter:
    """Handler que grava o valor do evento num caminho do estado (o controle ligado sem handler)."""

    __slots__ = ("path", "wrap")

    def __init__(self, path: tuple[str | int, ...], wrap: Callable[[Any], Any] | None = None) -> None:
        self.path = path
        self.wrap = wrap

    def __call__(self, draft: State, value: Any) -> None:
        write_path(draft, self.path, self.wrap(value) if self.wrap else value)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Setter) and other.path == self.path

    def __hash__(self) -> int:
        return hash(self.path)

    def __repr__(self) -> str:
        return f"Setter({'.'.join(map(str, self.path))})"


def bind(target: Any, *, kind: str = "valor") -> tuple[Any, Setter | None]:
    """Valor atual e quem grava, para um controle que recebeu um `FieldRef`, um `Field` ou um valor simples.

    - `Switch(Dash.dark)`: lê `s.dark` e grava sozinho.
    - `Input(s.name)`: acha o `Field` pela identidade, lê o texto e grava um `Field` novo.
    - `Switch(True, on_change=...)`: só o valor; quem grava é o handler.
    """
    if isinstance(target, FieldRef):
        state = current_builder().state
        path = find_path(state, target)
        if path is None:
            raise LookupError(f"{target!r}: não há um {target.owner.__name__} no estado da app")
        return read_path(state, path), Setter(path)
    if isinstance(target, Field):
        builder = _builder.get(None)
        path = find_path(builder.state, target) if builder else None
        if path is None:
            return target.value, None  # um Field solto (fora do estado): só exibe
        return target.value, Setter(path, Field)
    if isinstance(target, State):
        raise TypeError(f"passe um campo ({type(target).__name__}.campo) para ligar o {kind}, não o estado inteiro")
    return target, None


# ---------------------------------------------------------------- diff


def assign(node: Node, ids: Iterator[int]) -> Node:
    node.id = next(ids)
    for child in node.children:
        assign(child, ids)
    return node


def diff(old: Node, new: Node, ids: Iterator[int], out: list[list[Any]]) -> None:
    """Acrescenta em `out` os patches que levam `old` a `new`; `new` herda os ids de `old` onde casar."""
    if old is new:
        return  # subárvore reaproveitada por `lazy`: nada mudou
    if old.kind != new.kind or old.key != new.key:
        out.append(["replace", old.id, assign(new, ids).to_json()])
        return
    new.id = old.id
    if old.props != new.props:
        for name, value in new.props.items():
            if old.props.get(name, UNSET) != value:
                out.append(["set", new.id, name, value])
        out.extend(["set", new.id, name, None] for name in old.props.keys() - new.props.keys())
    if old.events.keys() != new.events.keys():
        out.append(["set", new.id, "$on", sorted(new.events)])
    _diff_children(old, new, ids, out)


def _child_keys(children: list[Node]) -> list[Any]:
    """Chave de cada filho: a `key=`, ou (tipo, n-ésimo sem key desse tipo).

    Contar por tipo, e não pela posição, deixa um botão sem key depois de uma lista no lugar quando a lista muda.
    """
    seen: dict[str, int] = {}
    keys: list[Any] = []
    for child in children:
        if child.key is not None:
            keys.append(("k", child.key))
        else:
            n = seen.get(child.kind, 0)
            seen[child.kind] = n + 1
            keys.append(("i", child.kind, n))
    return keys


def _diff_children(old: Node, new: Node, ids: Iterator[int], out: list[list[Any]]) -> None:
    if not old.children and not new.children:
        return
    previous = dict(zip(_child_keys(old.children), old.children, strict=True))
    new_keys = _child_keys(new.children)
    wanted = set(new_keys)
    # remove primeiro: assim o índice de cada insert vale para o DOM como ele vai estar
    out.extend(["remove", c.id] for k, c in previous.items() if k not in wanted)
    old_index = {id(c): i for i, c in enumerate(old.children)}
    order_changed = False
    last_index = -1
    for i, (key, child) in enumerate(zip(new_keys, new.children, strict=True)):
        match = previous.get(key)
        if match is None:
            out.append(["insert", new.id, i, assign(child, ids).to_json()])
            continue
        diff(match, child, ids, out)
        position = old_index[id(match)]
        order_changed |= position < last_index
        last_index = position
    if order_changed:
        out.append(["order", new.id, [c.id for c in new.children]])


def iter_nodes(root: Node) -> Iterable[Node]:
    stack = [root]
    while stack:
        node = stack.pop()
        yield node
        stack.extend(node.children)
