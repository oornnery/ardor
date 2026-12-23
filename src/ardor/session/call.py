"""Running a handler: which state it runs on (root, sub-state, list item) and which arguments it takes."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from typing import TYPE_CHECKING, Any

from ..state import State, field_names, find_path, read_path, write_path
from ..tree import UNSET, Args, Callback

if TYPE_CHECKING:
    from .session import Session


@cache
def _positional_count(fn: Callable[..., Any], defaults: bool) -> int:
    """How many positional arguments the handler takes (decides whether it receives the event value); `defaults` also
    counts those that have one."""
    try:
        params = inspect.signature(fn).parameters.values()
    except TypeError, ValueError:
        return 2
    if any(p.kind is p.VAR_POSITIONAL for p in params):
        return 99
    named = [p for p in params if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
    return sum(defaults or p.default is p.empty for p in named)


def _owner(fn: Callable[..., Any]) -> type | None:
    """The class where the handler was defined (`Settings.toggle` → Settings), to find the right sub-state."""
    qualname = getattr(fn, "__qualname__", "")
    module = inspect.getmodule(fn)
    if "." not in qualname or module is None or "<locals>" in qualname:
        return None  # shortcut: handlers defined inside functions run on the root
    obj: Any = module
    for part in qualname.split(".")[:-1]:
        obj = getattr(obj, part, None)
    return obj if isinstance(obj, type) and issubclass(obj, State) else None


def _rebase_into(draft: State, current: State) -> None:
    """Copy the current state into the draft, keeping the sub-drafts the handler still holds."""
    for name in field_names(current):
        value = current.__dict__[name]
        mine = draft.__dict__.get(name)
        if isinstance(mine, State) and not mine.is_frozen and isinstance(value, State):
            _rebase_into(mine, value)
        else:
            draft.__dict__[name] = value


def _attach(draft: State, path: tuple[str | int, ...], target: State) -> None:
    """Put the async handler's sub-draft inside the root draft (which `_Steps` commits at each `await`)."""
    node = draft
    for name in path[:-1]:
        node = getattr(node, str(name))  # reading a frozen sub-state from a draft already makes it a draft
    node.__dict__[str(path[-1])] = target


@dataclass(eq=False)
class _ItemLink:
    """Async handler of a list item (tuple): the item's draft, where it is and the last committed version.

    A tuple holds no draft, so the item is written back to the path at each `await` and found again afterwards
    by identity (another event may have touched the list in between).
    """

    path: tuple[str | int, ...]
    target: State
    last: State
    size: int  # of the list the item is in

    def follow(self, draft: State) -> None:
        """After the `await`: find the item again, or raise if it left the list."""
        if (path := find_path(draft, self.last)) is not None:
            self.path = path
            return
        try:  # replaced by another event: what is in the same place counts, if the list kept its size
            items, item = read_path(draft, self.path[:-1]), read_path(draft, self.path)
        except IndexError, KeyError, AttributeError:
            items, item = (), None
        if len(items) != self.size or type(item) is not type(self.last):
            raise LookupError(f"{type(self.last).__name__}: the async handler's item is no longer in the state")
        _rebase_into(self.target, item)
        self.last = item


class Calls:
    """The `Session` part that calls a handler on the right piece of the draft."""

    def _target(self: Session, fn: Callable[..., Any], draft: State) -> tuple[State, tuple[str | int, ...]]:
        """The state the handler runs on: the root, its class's sub-state, or the instance of `item.toggle`."""
        instance = getattr(fn, "__self__", None)
        if isinstance(instance, State):
            if instance is self.state:
                return draft, ()
            path = find_path(draft, instance)  # by identity: the exact item of that list row
            if path is None:
                raise LookupError(
                    f"{getattr(fn, '__qualname__', fn)}: this {type(instance).__name__} is no longer in the state"
                )
        elif hasattr(fn, "__func__") and not isinstance(instance, type):
            name = getattr(fn, "__name__", "method")
            raise TypeError(
                f"{type(instance).__name__}.{name}: a handler is a State method or a function of the state, not a "
                f"method of another object; wrap it: lambda s: obj.{name}()"
            )
        else:
            owner = _owner(fn)
            if owner is None or isinstance(draft, owner):
                return draft, ()
            path = find_path(draft, owner)
            if path is None:
                raise LookupError(f"{getattr(fn, '__qualname__', fn)}: there is no {owner.__name__} in the app state")
        return read_path(draft, path).draft(), path

    def _call(self: Session, callback: Callback, data: Any, draft: State) -> Any:
        fn = getattr(callback.fn, "__func__", callback.fn)
        target, path = self._target(callback.fn, draft)
        args = [] if callback.value is UNSET else [callback.value]
        cleaned = data if data is UNSET or callback.clean is None else callback.clean(data)
        several = isinstance(cleaned, Args)  # the event has all these values: `desc=False` gets its own too
        if cleaned is not UNSET:
            args.extend(cleaned if several else [cleaned])
        result = fn(target, *args[: max(_positional_count(fn, several) - 1, 0)])
        if not path:
            return result
        if inspect.iscoroutine(result):
            if any(isinstance(step, int) for step in path):
                items = read_path(draft, path[:-1])
                self.items[id(draft)] = _ItemLink(path, target, read_path(draft, path), len(items))
            else:
                _attach(draft, path, target)  # the sub-state stays in the root draft: each await commits there
            return result
        write_path(draft, path, (result if isinstance(result, State) else target).freeze())
        return None
