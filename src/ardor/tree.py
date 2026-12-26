"""The node tree, view building and the diff that becomes patches.

A view is a function of the state that `yield`s nodes (or returns one). `with Row():` puts inside the row what
is produced in the block. On each change the whole view runs; `diff` compares with the previous tree (matching
children by `key`, or by position) and returns only the patches for what changed.
"""

from __future__ import annotations

import inspect
from collections.abc import Callable, Iterable, Iterator
from contextlib import suppress
from contextvars import ContextVar
from dataclasses import dataclass
from functools import cache
from itertools import count
from types import FunctionType
from typing import Any, ClassVar, Literal, Self

from .state import Field, FieldRef, State, find_path, read_path, write_path

UNSET: Any = type("Unset", (), {"__repr__": lambda self: "UNSET"})()


type Echo = Literal[False, True, "leave"]  # see `Node.on`


@dataclass(frozen=True, slots=True)
class Callback:
    """A handler and the `value=` that replaces the event value (for per-item actions, no lambda)."""

    fn: Callable[..., Any]
    value: Any = UNSET
    clean: Callable[[Any], Any] | None = None  # validates the page data before the user's handler sees it
    echo: Echo = False  # the page is told what ended up stored, even when the state did not change


_CARRY = frozenset({"change", "input"})  # events that always bring one value


def _after_state(fn: FunctionType, *, wrapped: bool) -> list[inspect.Parameter]:
    """The parameters that take the values of the event; none to judge when there is an `*args`."""
    params = list(inspect.signature(fn, follow_wrapped=wrapped).parameters.values())
    if any(p.kind is p.VAR_POSITIONAL for p in params):
        return []
    return [p for p in params if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)][1:]


@cache
def _check_takes(fn: FunctionType, given: int, most: int, where: str) -> None:
    """`TypeError` when `fn` would lose one of the `given` values, or asks for more than the `most` there can be."""
    needed = [p.name for p in _after_state(fn, wrapped=False) if p.default is p.empty]
    if len(needed) > most:
        raise TypeError(f"{where} passes {most} value(s): {fn.__qualname__} also asks for {needed[most]!r}")
    after = _after_state(fn, wrapped=True)  # the session counts the parameters under a decorator with `wraps`
    filled = sum(p.default is p.empty for p in after)
    if filled < min(given, len(after)):
        name = after[filled].name
        raise TypeError(
            f"{where}: {fn.__qualname__} would never get the value, because {name!r} has a default; "
            f"write {name!r} without one"
        )


def _named(fn: Any) -> bool:
    """A function of a module or a method: `lambda s, i=i: ...` and a `def` inside a view bind values by default."""
    path = fn.__qualname__.split(".") if inspect.isfunction(fn) else ["<lambda>"]
    return path[-1] != "<lambda>" and path[-2:-1] != ["<locals>"]


class Args(tuple[Any, ...]):
    """What a `clean` returns when the handler takes several arguments after the state instead of one."""


class Node:
    """A tree node. Subclasses define `kind` (the component name in the renderer)."""

    kind: ClassVar[str] = "box"
    held: ClassVar[str] = "value"  # the prop with the value of a control, which `echo` sends back

    __slots__ = ("_entered", "children", "data", "events", "id", "key", "props")

    def __init__(self, *children: Any, key: str | int | None = None, **props: Any) -> None:
        self.props: dict[str, Any] = {k: v for k, v in props.items() if v is not None}
        self.children: list[Node] = [coerce(c) for c in children if c is not None]
        self.events: dict[str, Callback] = {}
        self.key = key
        self.id = 0
        self.data: Any = None  # what stays in Python and does not go to JS (a table's rows)
        self._entered = False

    def on(
        self,
        name: str,
        fn: Callable[..., Any] | None,
        value: Any = UNSET,
        *,
        clean: Callable[[Any], Any] | None = None,
        echo: Echo = False,
        carries: bool = False,
    ) -> Self:
        """Bind an event to a handler. `fn=None` binds nothing (makes passing optional arguments easy).
        `clean` validates the data coming from the page; the handler receives what it returns.
        `echo`: when the handler ends, the page shows the node's value again if it differs from what the page sent
        (a clamp, or a state that kept the old value, still reaches the field). `"leave"`: only once the person leaves
        the field, for one that sends at each key; an empty text is then not sent back.
        `carries`: the event always brings one value (`change` and `input` do by their name)."""
        if fn is not None:
            has_value, carries = value is not UNSET, carries or name in _CARRY
            if (has_value or carries or name == "click") and _named(plain := getattr(fn, "__func__", fn)):
                given = has_value + carries
                _check_takes(plain, given, 1 + has_value, f"{type(self).__name__} on_{name}")
            self.events[name] = Callback(fn, value, clean, echo)
        return self

    def __enter__(self) -> Self:
        builder = _builder.get(None)
        if builder is None:
            raise RuntimeError(f"`with {type(self).__name__}(...)` only works inside a view")
        if self.children:
            raise TypeError(
                f"{type(self).__name__}: pass the children as arguments or through the `with` block, not both"
            )
        builder.add(self)
        builder.stack.append(self)
        self._entered = True
        return self

    def __exit__(self, *exc: object) -> None:
        builder = _builder.get(None)
        if builder is None:  # the view raised and the generator is being closed after the build: nothing to undo
            return
        builder.stack.pop()

    def transform_event(self, name: str, data: Any) -> Any:
        """Convert an event's data before the handler (the table swaps the index for the row)."""
        return data

    def follow(self, old: Node) -> None:
        """The diff matched this node with `old`, of the previous build: a component that remembers something between
        builds takes it from there."""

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
    """Plain text (`mono=True` for addresses and IDs). It is also what a `str` yielded by the view becomes."""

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
    """Several nodes with no box of their own (`display: contents`): the result of a `lazy` yielding several."""

    kind = "fragment"


class View(Node):
    """The root: a column that fills the window."""

    kind = "view"


def coerce(value: Any) -> Node:
    if isinstance(value, Node):
        return value
    if isinstance(value, (str, int, float)):
        return Text(value)
    if inspect.isgenerator(value):
        raise TypeError(
            "a sub-view (generator) was passed as an argument; use the block: `with Column(): yield sub_view(s)`"
        )
    raise TypeError(f"the view yielded {type(value).__name__}; yield a component or a text")


# ---------------------------------------------------------------- building


TableRows = tuple[Any, int]  # a table's rows object and its version


class Builder:
    """Run the view and gather the nodes. Exists only during the build (via ContextVar)."""

    def __init__(self, state: State, lazy_cache: dict[Any, Node], tables: dict[int, TableRows]) -> None:
        self.state = state
        self.stack: list[Node] = []
        self.lazy_prev = lazy_cache
        self.lazy_next: dict[Any, Node] = {}
        self.tables_prev = tables
        self.tables_next: dict[int, TableRows] = {}
        self.rows_kept: list[Any] = []  # holds the build's rows so their id is not reused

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
                    self.collect(item)  # `yield sub_view(x)`: the sub-view goes in the same place
                elif item is not None:
                    self.add(coerce(item))
        elif isinstance(result, (list, tuple)):
            for item in result:
                self.collect(item)
        else:
            self.add(coerce(result))

    def table_version(self, rows: Any) -> int:
        """Version of a table's rows: kept while the same rows object, or rows equal to the last build's, come back.
        A view that slices or sorts on every build makes a new, equal list; that must not refetch every row."""
        key = id(rows)
        known = self.tables_next.get(key) or self.tables_prev.get(key)
        if known is None or known[0] is not rows:
            known = _equal_rows(rows, self.tables_prev.values())
        version = known[1] if known else next(_versions)
        self.tables_next[key] = (rows, version)
        self.rows_kept.append(rows)
        return version


def _equal_rows(rows: Any, previous: Iterable[TableRows]) -> TableRows | None:
    for entry in previous:
        old = entry[0]
        if type(old) is type(rows) and len(old) == len(rows):
            with suppress(TypeError, ValueError):  # rows whose `==` is not a bool (arrays) count as changed
                if old == rows:
                    return entry
    return None


_builder: ContextVar[Builder] = ContextVar("ardor_builder")
_versions = count(1)


def current_builder() -> Builder:
    builder = _builder.get(None)
    if builder is None:
        raise RuntimeError("this only works while a view is being built")
    return builder


def build(
    view: Callable[..., Any],
    state: State,
    lazy_cache: dict[Any, Node] | None = None,
    tables: dict[int, TableRows] | None = None,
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
    """Two equal `key=` among siblings would confuse the diff (a node would be left orphaned on screen)."""
    for node in iter_nodes(root):
        keys = [c.key for c in node.children if c.key is not None]
        if len(keys) != len(set(keys)):
            repeated = next(k for k in keys if keys.count(k) > 1)
            raise ValueError(
                f"key={repeated!r} is repeated inside the same {node.kind}; each sibling needs a unique one"
            )


def lazy(fn: Callable[..., Any], *args: Any, key: str | int | None = None) -> Node:
    """Reuse the subtree of `fn(*args)` from the previous build when the arguments are the same.

    The arguments must be hashable (states, tuples, texts). The diff skips the whole subtree.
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


# ---------------------------------------------------------------- binding controls to the state


class Setter:
    """Handler that writes the event value to a state path (the control bound without a handler)."""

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


def bind(target: Any, *, kind: str = "value") -> tuple[Any, Setter | None]:
    """Current value and the writer, for a control that got a `FieldRef`, a `Field` or a plain value.

    - `Switch(Dash.dark)`: reads `s.dark` and writes on its own.
    - `Input(s.name)`: finds the `Field` by identity, reads the text and writes a new `Field`.
    - `Switch(True, on_change=...)`: the value only; the handler does the writing.
    """
    if isinstance(target, FieldRef):
        state = current_builder().state
        path = find_path(state, target)
        if path is None:
            raise LookupError(f"{target!r}: there is no {target.owner.__name__} in the app state")
        return read_path(state, path), Setter(path)
    if isinstance(target, Field):
        builder = _builder.get(None)
        path = find_path(builder.state, target) if builder else None
        if path is None:
            return target.value, None  # a loose Field (outside the state): display only
        return target.value, Setter(path, Field)
    if isinstance(target, State):
        raise TypeError(f"pass a field ({type(target).__name__}.field) to bind {kind}, not the whole state")
    return target, None


# ---------------------------------------------------------------- diff


def assign(node: Node, ids: Iterator[int]) -> Node:
    node.id = next(ids)
    for child in node.children:
        assign(child, ids)
    return node


def diff(old: Node, new: Node, ids: Iterator[int], out: list[list[Any]]) -> None:
    """Append to `out` the patches that take `old` to `new`; `new` inherits `old`'s ids where they match."""
    if old is new:
        return  # subtree reused by `lazy`: nothing changed
    if old.kind != new.kind or old.key != new.key:
        out.append(["replace", old.id, assign(new, ids).to_json()])
        return
    new.id = old.id
    new.follow(old)
    if old.props != new.props:
        for name, value in new.props.items():
            if old.props.get(name, UNSET) != value:
                out.append(["set", new.id, name, value])
        out.extend(["set", new.id, name, None] for name in old.props.keys() - new.props.keys())
    if old.events.keys() != new.events.keys():
        out.append(["set", new.id, "$on", sorted(new.events)])
    _diff_children(old, new, ids, out)


def _child_keys(children: list[Node]) -> list[Any]:
    """Key of each child: the `key=`, or (kind, n-th keyless one of that kind).

    Counting by kind, not by position, keeps a keyless button after a list in place when the list changes.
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
    # remove first: so each insert's index holds for the DOM as it will be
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
