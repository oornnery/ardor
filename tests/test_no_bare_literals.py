"""No page text bypasses the catalogue: a letter in a string literal that becomes visible text is a missing key.

Regex-level scan of `frontend/src/kinds/*.js` for the places that show text: `.textContent =`, `.title =`,
`.placeholder =`, `setAttribute("aria-label" | "title" | "placeholder" | ..., text)` and the text argument of
`UI.h(tag, cls, text)`. A literal there must be a catalogue key (`UI.t(...)`) or be listed in
`tests/literals_allowed.txt` (symbols, key names, code, with a comment saying why).
"""

from __future__ import annotations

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
HOLE = re.compile(r"\$\{\}")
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


def _blank_holes(text: str) -> str:
    """Every `${...}` of a template (nested strings and templates included) reduced to `${}`."""
    out, i = [], 0
    while (at := text.find("${", i)) != -1:
        out.append(text[i:at] + "${}")
        depth, i = 1, at + 2
        while i < len(text) and depth:
            c = text[i]
            if c in "\"'`":
                i = _skip_string(text, i)
                continue
            depth += (c == "{") - (c == "}")
            i += 1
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


def scan(source: str) -> list[str]:
    text = _blank_holes(COMMENTS.sub("", source))
    found: list[str] = []
    for m in ASSIGN.finditer(text):
        found += _bare(_expression(text, m.end(), ";")[0][0])
    for m in ATTR.finditer(text):
        found += _bare(_expression(text, m.end(), ",")[0][0])
    for m in HELPER.finditer(text):
        parts, _ = _expression(text, m.end(), ",")
        if len(parts) > 2:
            found += _bare(parts[2])
    return found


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
    """
    assert scan(code) == ["Close", "Remove ${}", "Hello "]


def test_no_page_text_is_a_bare_literal():
    ok = allowed()
    misses = {
        f"{path.name}: {text}"
        for path in sorted(KINDS.glob("*.js"))
        for text in scan(path.read_text("utf-8"))
        if text not in ok
    }
    assert sorted(misses) == [], (
        "user-visible literals outside the catalogue (add a key or list it in literals_allowed.txt)"
    )


def test_every_allowed_literal_is_still_in_use():
    seen = {text for path in KINDS.glob("*.js") for text in scan(path.read_text("utf-8"))}
    assert sorted(allowed() - seen) == []
