"""No page text bypasses the catalogue: a letter in a string literal that becomes visible text is a missing key.

Regex-level scan of `frontend/src/kinds/**/*.js` for the places that show text: `.textContent =`, `.title =`,
`.placeholder =`, `setAttribute("aria-label" | "title" | "placeholder" | ..., text)` and the text argument of
`UI.h(tag, cls, text)`. A literal there must be a catalogue key (`UI.t(...)`) or be listed in
`tests/literals_allowed.txt` (symbols, key names, code, with a comment saying why).
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
KINDS = HERE.parent / "frontend" / "src" / "kinds"
ALLOWED = HERE / "literals_allowed.txt"

STRING = r"""(?:"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`)"""
ASSIGN = re.compile(r"\.(?:textContent|title|placeholder|ariaLabel)\s*=(?!=)")
ATTR = re.compile(
    r"""setAttribute\(\s*["'](?:aria-label|aria-description|aria-roledescription|title|placeholder)["']\s*,"""
)
HELPER = re.compile(r"\bUI\.h\(")
OPERAND = re.compile(rf"(?:^|[?:]|\|\||\?\?|\+)\s*({STRING})")
LETTER = re.compile(r"[^\W\d_]")
CALL = re.compile(r"[\w$.]+\(")
HOLE = re.compile(r"\$\{\d*\}")
ESCAPE = re.compile(r"\\.")
COMMENTS = re.compile(r"/\*.*?\*/|(?<![:\"'\w])//[^\n]*", re.S)


def _skip_string(text: str, i: int) -> int:
    quote = text[i]
    i += 1
    while i < len(text) and text[i] != quote:
        i += 2 if text[i] == "\\" else 1
    return i + 1


def _expression(text: str, start: int, stops: str) -> tuple[list[str], int]:
    """The top-level pieces from `start` to a closing bracket or `;`, split at the `stops` that are commas."""
    parts, depth, begin, i = [], 0, start, start
    while i < len(text):
        c = text[i]
        if c in "\"'`":
            i = _skip_string(text, i)
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}" and depth == 0:
            break
        elif c in ")]}":
            depth -= 1
        elif depth == 0 and c in stops:
            if c == ";":
                break
            parts.append(text[begin:i])
            begin = i + 1
        i += 1
    parts.append(text[begin:i])
    return parts, i


def _blank_holes(text: str, holes: list[str]) -> str:
    """Every `${...}` of a template (nested strings and templates included) reduced to `${n}`; `holes[n]` keeps the
    expression that was inside."""
    out, i = [], 0
    while (at := text.find("${", i)) != -1:
        out.append(f"{text[i:at]}${{{len(holes)}}}")
        depth, i = 1, at + 2
        start = i
        while i < len(text) and depth:
            c = text[i]
            if c in "\"'`":
                i = _skip_string(text, i)
                continue
            depth += (c == "{") - (c == "}")
            i += 1
        holes.append(text[start : i - 1])
    return "".join(out) + text[i:]


def _strip_calls(expr: str) -> str:
    """The expression without its calls (`UI.t("a.b")`, `String(x)`): what is left are the bare operands."""
    while (m := CALL.search(expr)) is not None:
        _, end = _expression(expr, m.end(), "")
        expr = expr[: m.start()] + "0" + expr[end + 1 :]
    return expr


def _bare(expr: str) -> list[str]:
    """String literals used as the value itself: `"a"`, `x ? "a" : "b"`, `x || "a"`."""
    found = []
    for m in OPERAND.finditer(_strip_calls(expr)):
        literal = m.group(1)
        if LETTER.search(ESCAPE.sub("", HOLE.sub("", literal[1:-1]))):
            found.append(literal[1:-1])
    return found


def _shown(expr: str, holes: list[str]) -> list[str]:
    """The bare literals of a shown expression, and those inside the `${...}` holes of its templates (a count word
    picked there is shown too)."""
    found = _bare(expr)
    for literal in re.findall(STRING, _strip_calls(expr)):
        for n in re.findall(r"\$\{(\d+)\}", literal):
            inner: list[str] = []
            found += _shown(_blank_holes(holes[int(n)], inner), inner)
    return found


def scan(source: str) -> list[str]:
    holes: list[str] = []
    text = _blank_holes(COMMENTS.sub("", source), holes)
    found: list[str] = []
    for m in ASSIGN.finditer(text):
        found += _shown(_expression(text, m.end(), ";")[0][0], holes)
    for m in ATTR.finditer(text):
        found += _shown(_expression(text, m.end(), ",")[0][0], holes)
    for m in HELPER.finditer(text):
        parts, _ = _expression(text, m.end(), ",")
        if len(parts) > 2:
            found += _shown(parts[2], holes)
    return [re.sub(r"\$\{\d+\}", "${}", literal) for literal in found]


def allowed() -> set[str]:
    lines = ALLOWED.read_text(encoding="utf-8").splitlines()
    return {line for line in lines if line and not line.startswith("#")}


def test_scanner_finds_the_places_that_show_text():
    code = """
    el.textContent = open ? "Close" : UI.t("common.open");
    UI.h("span", "ui-x", "Hello " + name);
    UI.h("span", "ui-x", UI.t("a.b"));
    btn.setAttribute("aria-label", `Remove ${name}`);
    btn.setAttribute("data-x", "Plain");
    el.title = "×";
    count.textContent = `${n} ${n === 1 ? "result" : "results"}`;
    """
    assert scan(code) == ["Close", "result", "results", "Remove ${}", "Hello "]


def test_no_page_text_is_a_bare_literal():
    ok = allowed()
    misses = {
        f"{path.relative_to(KINDS).as_posix()}: {text}"
        for path in sorted(KINDS.rglob("*.js"))
        for text in scan(path.read_text("utf-8"))
        if text not in ok
    }
    assert sorted(misses) == [], (
        "user-visible literals outside the catalogue (add a key or list it in literals_allowed.txt)"
    )


def test_every_allowed_literal_is_still_in_use():
    seen = {text for path in KINDS.rglob("*.js") for text in scan(path.read_text("utf-8"))}
    assert sorted(allowed() - seen) == []


COMPONENTS = HERE.parent / "src" / "ardor" / "components"
TEXT_PARAMS = re.compile(r"label|placeholder|title|empty|description|tooltip|caption|hint|name_text")
PY_ATTR = re.compile(r"""<[a-z][^>"']*(?:aria-label|title|placeholder|alt)=\\?["'][^"'{}<>]*[A-Za-z]""")
PY_ALLOWED = {("dataview/fields.py", "to_label")}  # `to_label="name"` is a field name, not text


def _python_text_defaults() -> list[str]:
    """A parameter that names visible text (`label`, `placeholder`...) with a string default: English in the code."""
    found = []
    for path in sorted(COMPONENTS.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text("utf-8"))):
            if not isinstance(node, ast.FunctionDef):
                continue
            args = node.args
            pairs = [*zip(args.args[len(args.args) - len(args.defaults) :], args.defaults, strict=True)]
            pairs += [(a, d) for a, d in zip(args.kwonlyargs, args.kw_defaults, strict=True) if d is not None]
            for arg, default in pairs:
                text = isinstance(default, ast.Constant) and isinstance(default.value, str) and default.value
                if (
                    text
                    and TEXT_PARAMS.search(arg.arg)
                    and (path.relative_to(COMPONENTS).as_posix(), arg.arg) not in PY_ALLOWED
                ):
                    found.append(f"{path.name}: {node.name}({arg.arg}={default.value!r})")
    return found


def test_no_component_parameter_defaults_to_english_text():
    assert _python_text_defaults() == [], "a default text belongs in the catalogue (`pick(value, key)`)"


def test_no_python_markup_carries_a_literal_label():
    found = [
        f"{path.name}: {m.group()}"
        for path in sorted(COMPONENTS.rglob("*.py"))
        for m in PY_ATTR.finditer(path.read_text("utf-8"))
    ]
    assert found == [], "a label in HTML built by Python must come from `t(key)`"
