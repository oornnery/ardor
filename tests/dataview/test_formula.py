"""DataView formulas: the closed evaluator accepts arithmetic and refuses everything else."""

from typing import Any

import pytest

from ardor import formula_error
from ardor.components.dataview.formula import ERR, MAX_LEN, evaluate, names_in, parse

ENV = {"price": 3, "qty": 4, "name": "ab", "on": True}


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("price * qty", 12),
        ("price + qty * 2", 11),
        ("-price + 10 % 4", -1),
        ("price / 2", 1.5),
        ("name + 'cd'", "abcd"),
        ("name * 3", "ababab"),
        ("len(name) + 1", 3),
        ("price < qty and not on == False", True),
        ("price > qty or on", True),
        ("1 < price < 5", True),
        ("if(qty > 3, 'big', 'small')", "big"),
        ("if(qty == 0, 0, price / qty)", 0.75),
        ("sum(price, qty, 1)", 8),
        ("min(price, qty)", 3),
        ("max(price, qty, 10)", 10),
        ("round(price / 7, 2)", 0.43),
        ("round(2.6)", 3),
        ("abs(price - qty)", 1),
        ("'if(x)' + name", "if(x)ab"),
    ],
)
def test_formula_gives_its_value(text, want):
    assert evaluate(text, ENV) == want


def test_if_is_lazy_so_the_other_branch_may_fail():
    assert evaluate("if(qty == 4, 1, price / 0)", ENV) == 1


@pytest.mark.parametrize(
    "text",
    [
        "__import__('os').system('true')",
        "().__class__",
        "price.real",
        "open('/etc/passwd')",
        "eval('1')",
        "exec('x=1')",
        "compile('1', 'x', 'eval')",
        "getattr(price, 'real')",
        "[1, 2][0]",
        "{'a': 1}",
        "[x for x in (1, 2)]",
        "lambda: 1",
        "price ** 2",
        "2 ** 10 ** 10",
        "price // 2",
        "(price := 3)",
        "f'{price}'",
        "price if qty else 1",
        "sum(*[1, 2])",
        "sum(a=1)",
        "price; qty",
        "x = 1",
        "await price",
        "name[0]",
        "b'x'",
        "1j",
        "...",
    ],
)
def test_hostile_formula_is_refused(text):
    with pytest.raises(ValueError, match=r"."):
        parse(text)
    assert evaluate(text, ENV) == ERR
    assert formula_error(text, ENV) is not None


@pytest.mark.parametrize(
    "text",
    [
        "'a' * 1000",
        "'a' * 10 * 10 * 10 * 10",
        "999999999999999999999 * 2",
        "1e308 * 10",
        "99999999999 * 99999999999",
        "'x' * -1",
        "name * 2.5",
        "(" * 150 + "1" + ")" * 150,
        "-" * 290 + "1",
        "+".join(["1"] * 200),
        "1" * (MAX_LEN + 1),
        "1 +" * 100 + " 1",
    ],
)
def test_huge_or_deep_formula_is_an_error_value_not_an_exception(text):
    assert evaluate(text, ENV) == ERR


@pytest.mark.parametrize(
    "text",
    ["price / 0", "price % 0", "name + 1", "name < 1", "sum()", "len(price)", "round(price, 99)", "min('a', 'b')"],
)
def test_a_row_that_cannot_be_computed_gives_err(text):
    assert evaluate(text, ENV) == ERR


def test_formula_error_names_the_problem():
    assert formula_error("price * qty", ["price", "qty"]) is None
    assert formula_error("price * oops", ["price", "qty"]) == "unknown field 'oops'"
    assert formula_error("", ["price"]) == "the formula is empty"
    assert "not valid" in str(formula_error("price *", ["price"]))
    assert "not allowed" in str(formula_error("price ** 2", ["price"]))
    text: Any = None  # not even a text
    assert formula_error(text, ["price"]) is not None


def test_names_in_leaves_out_function_names():
    assert names_in("sum(price, qty) + len(name)") == {"price", "qty", "name"}
