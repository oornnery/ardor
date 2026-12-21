"""Formulas for `DataView`: a small closed evaluator for text a user may type, like `price * qty`.

The text is parsed with `ast.parse(mode="eval")` and the tree is walked against a whitelist; nothing is compiled
or run by Python. Allowed: numbers, texts, `True`/`False`/`None`, field names, `+ - * / %`, unary `-`, comparisons,
`and` / `or` / `not` and the calls `if(cond, a, b)`, `sum`, `min`, `max`, `round`, `len` and `abs`. No attribute,
subscript, lambda, comprehension, power or any other call. Length, node count, depth and the size of numbers and
texts are capped, so a hostile text cannot hang the page.

`formula_error(text, fields)` says why a text is not valid (for the app to show next to its input); `evaluate`
turns a problem in one row (division by zero, a text plus a number) into the value `ERR`, never an exception.
"""

from __future__ import annotations

import ast
import math
import operator
import re
from collections.abc import Callable, Iterable
from functools import lru_cache
from typing import Any, TypeGuard

MAX_LEN = 300  # characters of the formula text
MAX_NODES = 150  # nodes in the syntax tree
MAX_DEPTH = 50  # nesting of the syntax tree
MAX_NUM = 10**15  # largest number a constant or a result may have
MAX_STR = 500  # characters of a text result

_FUNCS = ("if", "sum", "min", "max", "round", "len", "abs")
_ARITH = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Mod)
_ORDER: dict[type, Callable[[Any, Any], Any]] = {
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
}
_COMPARE = (ast.Eq, ast.NotEq, *_ORDER)
# `if` is a Python keyword: before parsing, `if(` becomes `iff(` (a quoted text is left as it is)
_IF_CALL = re.compile(r"""("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')|\bif(?=\s*\()""")


class Err(str):
    """The value of a cell that could not be computed: shown as its text (`#ERR`, `#CYCLE`)."""

    __slots__ = ()


ERR = Err("#ERR")
CYCLE = Err("#CYCLE")


def is_number(value: Any) -> TypeGuard[int | float]:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _check(node: ast.AST, depth: int) -> None:
    """Raise `ValueError` unless the tree only holds what the whitelist allows."""
    if depth > MAX_DEPTH:
        raise ValueError("formula is nested too deeply")
    if not isinstance(node, ast.expr):
        return  # operators and contexts: their classes were checked by the parent
    match node:
        case ast.Constant(value=v) if v is None or isinstance(v, (bool, str)):
            if isinstance(v, str) and len(v) > MAX_STR:
                raise ValueError("text in the formula is too long")
        case ast.Constant(value=v) if is_number(v):
            if not math.isfinite(v) or abs(v) > MAX_NUM:
                raise ValueError("number in the formula is too large")
        case ast.Name():
            pass
        case ast.BinOp(op=op) if isinstance(op, _ARITH):
            pass
        case ast.UnaryOp(op=op) if isinstance(op, (ast.USub, ast.UAdd, ast.Not)):
            pass
        case ast.BoolOp():
            pass
        case ast.Compare(ops=ops) if all(isinstance(op, _COMPARE) for op in ops):
            pass
        case ast.Call(func=ast.Name(id=name), keywords=[]) if _fn(name) in _FUNCS:
            pass
        case _:
            raise ValueError(f"{type(node).__name__} is not allowed in a formula")
    for child in ast.iter_child_nodes(node):
        if not (isinstance(node, ast.Call) and child is node.func):
            _check(child, depth + 1)


def _fn(name: str) -> str:
    return "if" if name == "iff" else name


@lru_cache(maxsize=256)
def parse(text: str) -> ast.expr:
    """The checked syntax tree of a formula; `ValueError` says what is wrong with it."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("the formula is empty")
    if len(text) > MAX_LEN:
        raise ValueError(f"the formula is longer than {MAX_LEN} characters")
    try:
        tree = ast.parse(_IF_CALL.sub(lambda m: m.group(1) or "iff", text.strip()), mode="eval")
    except (SyntaxError, MemoryError, RecursionError) as exc:
        raise ValueError("the formula is not valid") from exc
    if sum(1 for _ in ast.walk(tree)) > MAX_NODES:
        raise ValueError("the formula is too long")
    _check(tree.body, 0)
    return tree.body


def names_in(text: str) -> frozenset[str]:
    """The field names a formula uses; `ValueError` if the text is not a valid formula."""
    tree = parse(text)
    called = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    return frozenset(n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id not in called)


def formula_error(text: str, fields: Iterable[Any]) -> str | None:
    """Why `text` cannot be a formula over `fields` (names, or objects with a `name`), or `None` if it can."""
    known = {f if isinstance(f, str) else f.name for f in fields}
    try:
        unknown = sorted(names_in(text) - known)
    except (ValueError, TypeError) as exc:
        return str(exc)
    return f"unknown field {unknown[0]!r}" if unknown else None


# ---------------------------------------------------------------- evaluation


def _fit(value: Any) -> Any:
    """The result, if it is small enough."""
    if is_number(value) and (not math.isfinite(value) or abs(value) > MAX_NUM):
        raise ValueError("number too large")
    if isinstance(value, str) and len(value) > MAX_STR:
        raise ValueError("text too long")
    return value


def _need_numbers(*values: Any) -> None:
    if not all(is_number(v) for v in values):
        raise TypeError("a number was expected")


def _arith(op: ast.operator, a: Any, b: Any) -> Any:
    if isinstance(op, ast.Add) and isinstance(a, str) and isinstance(b, str):
        return a + b
    if isinstance(op, ast.Mult) and isinstance(a, str) != isinstance(b, str):
        text, count = (a, b) if isinstance(a, str) else (b, a)
        if not isinstance(count, int) or isinstance(count, bool) or count < 0 or len(text) * count > MAX_STR:
            raise ValueError("text repeated too many times")
        return text * count
    _need_numbers(a, b)
    match op:
        case ast.Add():
            return a + b
        case ast.Sub():
            return a - b
        case ast.Mult():
            return a * b
        case ast.Div():
            return a / b
        case _:
            return a % b


def _compare(a: Any, op: ast.cmpop, b: Any) -> bool:
    if isinstance(op, ast.Eq):
        return a == b
    if isinstance(op, ast.NotEq):
        return a != b
    if not (is_number(a) and is_number(b)) and not (isinstance(a, str) and isinstance(b, str)):
        raise TypeError("these values cannot be ordered")
    return _ORDER[type(op)](a, b)


def _call(name: str, args: list[ast.expr], env: dict[str, Any]) -> Any:
    if _fn(name) == "if":
        if len(args) != 3:
            raise ValueError("if() takes a condition and two values")
        return _eval(args[1] if _eval(args[0], env) else args[2], env)
    values = [_eval(a, env) for a in args]
    if name != "len":
        _need_numbers(*values)
    match name, values:
        case "sum", [*_] if values:
            return sum(values)
        case "min" | "max", [*_] if values:
            return (min if name == "min" else max)(values)
        case "abs", [x]:
            return abs(x)
        case "round", [x]:
            return round(x)
        case "round", [x, n] if isinstance(n, int) and 0 <= n <= 10:
            return round(x, n)
        case "len", [str() as s]:
            return len(s)
    raise ValueError(f"wrong arguments for {name}()")


def _eval(node: ast.expr, env: dict[str, Any]) -> Any:
    match node:
        case ast.Constant(value=v):
            return v
        case ast.Name(id=name):
            if name not in env:
                raise ValueError(f"unknown field {name!r}")
            return env[name]
        case ast.UnaryOp(op=ast.Not(), operand=x):
            return not _eval(x, env)
        case ast.UnaryOp(op=op, operand=x):
            value = _eval(x, env)
            _need_numbers(value)
            return _fit(-value if isinstance(op, ast.USub) else value)
        case ast.BinOp(left=a, op=op, right=b):
            return _fit(_arith(op, _eval(a, env), _eval(b, env)))
        case ast.BoolOp(op=op, values=parts):
            result: Any = isinstance(op, ast.And)
            for part in parts:
                result = _eval(part, env)
                if bool(result) != isinstance(op, ast.And):
                    break
            return result
        case ast.Compare(left=left, ops=ops, comparators=rights):
            a = _eval(left, env)
            for op, right in zip(ops, rights, strict=True):
                b = _eval(right, env)
                if not _compare(a, op, b):
                    return False
                a = b
            return True
        case ast.Call(func=ast.Name(id=name), args=args):
            return _fit(_call(name, args, env))
    raise ValueError("not allowed")  # unreachable after `parse`


def evaluate(text: str, env: dict[str, Any]) -> Any:
    """The value of the formula over `env` (name → value), or `ERR` when this row cannot be computed.

    A text that is not a valid formula gives `ERR` too; `formula_error` is how the app tells the person why.
    """
    try:
        return _eval(parse(text), env)
    except ValueError, TypeError, ArithmeticError, RecursionError:
        return ERR
