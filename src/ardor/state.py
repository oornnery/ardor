"""App state: a frozen class that only changes in a draft, during a handler.

A `State` is a dataclass. Outside a handler, assigning raises. Each event gets a draft (a copy where
assigning is allowed); when the handler ends, the library freezes the draft as the new state.

`Dash.dark`, read on the class, returns a `FieldRef`: it points at the field and lets a control read and write it
without a handler (`Switch(Dash.dark)`). `Field` is an `Input`'s text, bound by object identity.
"""

from __future__ import annotations

import copy
import dataclasses
from annotationlib import Format, get_annotations
from collections.abc import Iterator
from typing import TYPE_CHECKING, Any, ClassVar, Self, dataclass_transform

type Path = tuple[str | int, ...]


class FrozenStateError(AttributeError):
    """Assignment outside a handler."""


@dataclasses.dataclass(frozen=True, slots=True)
class Field:
    """Editable text. `Input(s.name)` finds this object in the state by identity and writes to it on its own."""

    value: str = ""

    def __str__(self) -> str:
        return self.value


class FieldRef:
    """What a field returns when read on the class (`Dash.dark`). On instances, it returns the value."""

    __slots__ = ("name", "owner")

    def __init__(self, owner: type[State], name: str) -> None:
        self.owner = owner
        self.name = name

    def __get__(self, obj: State | None, owner: type | None = None) -> Any:
        if obj is None:
            return self
        value = obj.__dict__[self.name]
        if isinstance(value, State) and value.is_frozen and not obj.is_frozen:
            value = value.draft()  # in a draft, the sub-state read also becomes a draft
            obj.__dict__[self.name] = value
        return value

    def __set__(self, obj: State, value: Any) -> None:
        if obj.__dict__.get("_frozen", False):
            raise FrozenStateError(_frozen_message(obj, self.name))
        obj.__dict__[self.name] = value

    def __repr__(self) -> str:
        return f"{self.owner.__name__}.{self.name}"


def _frozen_message(obj: object, name: str) -> str:
    return (
        f"{type(obj).__name__}.{name}: state only changes inside a handler. "
        "Outside one, use .set(...) to get a changed copy."
    )


_RESERVED = frozenset({"draft", "freeze", "snapshot", "set", "is_frozen"})


@dataclass_transform()
class State:
    """State base. Subclasses declare fields like a dataclass; methods become handlers."""

    if TYPE_CHECKING:  # each subclass is a dataclass: tells the checker `dataclasses.fields` takes it
        __dataclass_fields__: ClassVar[dict[str, dataclasses.Field[Any]]]

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        # FORWARDREF: a type imported only under TYPE_CHECKING must not be evaluated here
        clash = _RESERVED & set(get_annotations(cls, format=Format.FORWARDREF))
        if clash:
            raise TypeError(
                f"{cls.__name__}: the field {sorted(clash)[0]!r} would hide a State method; use another name"
            )
        dataclasses.dataclass(cls)
        cls.__hash__ = object.__hash__  # allows a State as another's default value (it is immutable from outside)
        for f in dataclasses.fields(cls):
            setattr(cls, f.name, FieldRef(cls, f.name))

    def __post_init__(self) -> None:
        for f in dataclasses.fields(self):
            value = self.__dict__[f.name]
            if isinstance(value, Field) and value is f.default:
                # each instance gets its own Field: binding by identity must not mix up two fields
                self.__dict__[f.name] = Field(value.value)
        self.__dict__["_frozen"] = True

    @property
    def is_frozen(self) -> bool:
        return self.__dict__.get("_frozen", False)

    def __setattr__(self, name: str, value: Any) -> None:
        if self.__dict__.get("_frozen", False):
            raise FrozenStateError(_frozen_message(self, name))
        object.__setattr__(self, name, value)

    def __delattr__(self, name: str) -> None:
        raise FrozenStateError(_frozen_message(self, name))

    def draft(self) -> Self:
        """A copy where assigning is allowed. The library creates one per event; rarely needs calling."""
        clone = copy.copy(self)
        clone.__dict__["_frozen"] = False
        return clone

    def freeze(self) -> Self:
        """Freeze this draft and the sub-states that became drafts inside it."""
        for name in field_names(self):
            value = self.__dict__[name]
            if isinstance(value, State) and not value.is_frozen:
                value.freeze()
        self.__dict__["_frozen"] = True
        return self

    def snapshot(self) -> Self:
        """Frozen copy of a draft that stays in use (async handlers freeze at each `await`)."""
        clone = copy.copy(self)
        for name in field_names(self):
            value = clone.__dict__[name]
            if isinstance(value, State) and not value.is_frozen:
                clone.__dict__[name] = value.snapshot()
        clone.__dict__["_frozen"] = True
        return clone

    def set(self, **changes: Any) -> Self:
        """Frozen copy with the fields replaced; the original does not change."""
        clone = self.draft()
        for name, value in changes.items():
            if name not in field_names(self):
                raise AttributeError(f"{type(self).__name__} has no field {name!r}")
            setattr(clone, name, value)
        return clone.freeze()


def field_names(state: State) -> tuple[str, ...]:
    return tuple(f.name for f in dataclasses.fields(state))


# ---------------------------------------------------------------- paths inside the state


def _children(value: Any, path: Path) -> Iterator[tuple[Path, Any]]:
    """The values inside a state: State fields and tuple items, with the path of each."""
    if isinstance(value, State):
        for name in field_names(value):
            yield (*path, name), value.__dict__[name]
    elif isinstance(value, tuple):
        for i, item in enumerate(value):
            if isinstance(item, (State, tuple, Field)):
                yield (*path, i), item


def walk(root: State) -> Iterator[tuple[Path, Any]]:
    """Walk the state breadth-first: the root, then the fields, then what is inside them."""
    queue: list[tuple[Path, Any]] = [((), root)]
    while queue:
        path, value = queue.pop(0)
        yield path, value
        queue.extend(_children(value, path))


def find_path(root: State, target: FieldRef | Field | State | type) -> Path | None:
    """Where the target is: a `FieldRef`'s field, a `Field`/`State` (by identity) or the first instance of a class."""
    for path, value in walk(root):
        if isinstance(target, FieldRef):
            if isinstance(value, target.owner):
                return (*path, target.name)
        elif isinstance(target, type):
            if isinstance(value, target):
                return path
        elif value is target:
            return path
    return None


def read_path(root: Any, path: Path) -> Any:
    value = root
    for step in path:
        value = value[step] if isinstance(step, int) else value.__dict__[step]
    return value


def write_path(obj: Any, path: Path, value: Any) -> Any:
    """Write `value` at the path and return the object (the root draft changes in place; the rest becomes a copy)."""
    head, *rest = path
    if rest:
        child = obj[head] if isinstance(head, int) else obj.__dict__[head]
        value = write_path(child, tuple(rest), value)
    if isinstance(head, int):
        return (*obj[:head], value, *obj[head + 1 :])
    if isinstance(obj, State) and not obj.is_frozen:
        setattr(obj, head, value)
        return obj
    return obj.set(**{head: value})
