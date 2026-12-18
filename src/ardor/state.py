"""Estado da app: uma classe congelada que só muda num rascunho, durante um handler.

Um `State` é um dataclass. Fora de um handler, atribuir dá erro. Cada evento recebe um rascunho (uma cópia
em que atribuir é permitido); quando o handler termina, a lib congela o rascunho como o novo estado.

`Dash.dark`, lido na classe, devolve um `FieldRef`: aponta para o campo e deixa um controle ler e gravar nele
sem handler (`Switch(Dash.dark)`). `Field` é o texto de um `Input`, ligado pela identidade do objeto.
"""

from __future__ import annotations

import copy
import dataclasses
from collections.abc import Iterator
from typing import Any, Self, dataclass_transform

type Path = tuple[str | int, ...]


class FrozenStateError(AttributeError):
    """Atribuição fora de um handler."""


@dataclasses.dataclass(frozen=True, slots=True)
class Field:
    """Texto editável. `Input(s.name)` acha este objeto no estado pela identidade e grava nele sozinho."""

    value: str = ""

    def __str__(self) -> str:
        return self.value


class FieldRef:
    """O que um campo devolve quando lido na classe (`Dash.dark`). Nas instâncias, devolve o valor."""

    __slots__ = ("name", "owner")

    def __init__(self, owner: type[State], name: str) -> None:
        self.owner = owner
        self.name = name

    def __get__(self, obj: State | None, owner: type | None = None) -> Any:
        if obj is None:
            return self
        value = obj.__dict__[self.name]
        if isinstance(value, State) and value.is_frozen and not obj.is_frozen:
            value = value.draft()  # num rascunho, o sub-estado lido também vira rascunho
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
        f"{type(obj).__name__}.{name}: o estado só muda dentro de um handler. "
        "Fora dele, use .set(...) para ter uma cópia alterada."
    )


_RESERVED = frozenset({"draft", "freeze", "snapshot", "set", "is_frozen"})


@dataclass_transform()
class State:
    """Base do estado. Subclasses declaram campos como num dataclass; métodos viram handlers."""

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        clash = _RESERVED & set(getattr(cls, "__annotations__", {}))
        if clash:
            raise TypeError(
                f"{cls.__name__}: o campo {sorted(clash)[0]!r} esconderia um método do State; use outro nome"
            )
        dataclasses.dataclass(cls)
        cls.__hash__ = object.__hash__  # permite um State como valor padrão de outro (é imutável por fora)
        for f in dataclasses.fields(cls):  # ty: ignore[invalid-argument-type]
            setattr(cls, f.name, FieldRef(cls, f.name))

    def __post_init__(self) -> None:
        for f in dataclasses.fields(self):  # ty: ignore[invalid-argument-type]
            value = self.__dict__[f.name]
            if isinstance(value, Field) and value is f.default:
                # cada instância ganha o seu Field: a ligação pela identidade não pode confundir dois campos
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
        """Uma cópia em que atribuir é permitido. A lib cria uma por evento; raramente é preciso chamar."""
        clone = copy.copy(self)
        clone.__dict__["_frozen"] = False
        return clone

    def freeze(self) -> Self:
        """Congela este rascunho e os sub-estados que viraram rascunho dentro dele."""
        for name in field_names(self):
            value = self.__dict__[name]
            if isinstance(value, State) and not value.is_frozen:
                value.freeze()
        self.__dict__["_frozen"] = True
        return self

    def snapshot(self) -> Self:
        """Cópia congelada de um rascunho que continua em uso (os handlers async congelam a cada `await`)."""
        clone = copy.copy(self)
        for name in field_names(self):
            value = clone.__dict__[name]
            if isinstance(value, State) and not value.is_frozen:
                clone.__dict__[name] = value.snapshot()
        clone.__dict__["_frozen"] = True
        return clone

    def set(self, **changes: Any) -> Self:
        """Cópia congelada com os campos trocados; o original não muda."""
        clone = self.draft()
        for name, value in changes.items():
            if name not in field_names(self):
                raise AttributeError(f"{type(self).__name__} não tem o campo {name!r}")
            setattr(clone, name, value)
        return clone.freeze()


def field_names(state: State) -> tuple[str, ...]:
    return tuple(f.name for f in dataclasses.fields(state))  # ty: ignore[invalid-argument-type]


# ---------------------------------------------------------------- caminhos dentro do estado


def _children(value: Any, path: Path) -> Iterator[tuple[Path, Any]]:
    """Os valores dentro de um estado: campos de State e itens de tuplas, com o caminho de cada um."""
    if isinstance(value, State):
        for name in field_names(value):
            yield (*path, name), value.__dict__[name]
    elif isinstance(value, tuple):
        for i, item in enumerate(value):
            if isinstance(item, (State, tuple, Field)):
                yield (*path, i), item


def walk(root: State) -> Iterator[tuple[Path, Any]]:
    """Percorre o estado em largura: a raiz, depois os campos, depois o que há dentro deles."""
    queue: list[tuple[Path, Any]] = [((), root)]
    while queue:
        path, value = queue.pop(0)
        yield path, value
        queue.extend(_children(value, path))


def find_path(root: State, target: FieldRef | Field | State | type) -> Path | None:
    """Onde está o alvo: campo de um `FieldRef`, um `Field`/`State` (por identidade) ou 1ª instância de uma classe."""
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
    """Grava `value` no caminho e devolve o objeto (o rascunho raiz muda no lugar; o resto vira cópia)."""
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
