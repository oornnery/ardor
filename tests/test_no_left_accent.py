"""No left accent bar anywhere: a left border is only a 1px separator in the border colour."""

import re
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
LEFT = re.compile(r"(border-(?:left|inline-start)(?:-(?:width|color|style))?)\s*:\s*([^;}]+)")
INSET_BAR = re.compile(r"box-shadow\s*:\s*inset\s+-?\d*\.?\d+px\s+0\b")
JS_LEFT = re.compile(r"borderLeft(?:Color|Width)?\s*:\s*\"([^\"]+)\"")
CARET = ".cm-cursor"  # the editor caret is drawn as a left border: not an accent
QUIET = ("0", "none", "transparent", "1px", "var(--border)")


def _is_quiet(prop: str, value: str) -> bool:
    """A left border that is no accent: nothing, 1px wide, or in the border colour."""
    words = value.replace("!important", "").split()
    if prop.endswith("-width"):
        return all(w in ("0", "1px") for w in words)
    if prop.endswith("-color"):
        return all(w in ("transparent", "var(--border)") for w in words)
    if prop.endswith("-style"):
        return True
    return all(w in QUIET or w == "solid" for w in words)


def _offenders() -> list[str]:
    found = []
    for path in sorted((FRONTEND / "css").rglob("*.css")):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for prop, value in LEFT.findall(line):
                if not _is_quiet(prop, value.strip()):
                    found.append(f"{path.name}:{n}: {prop}: {value.strip()}")
            if INSET_BAR.search(line):
                found.append(f"{path.name}:{n}: {line.strip()}")
    for path in sorted((FRONTEND / "src").rglob("*.js")):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for value in [] if CARET in line else JS_LEFT.findall(line):
                if value not in ("none", "0", "var(--border)"):
                    found.append(f"{path.name}:{n}: borderLeft {value}")
    return found


def test_no_left_border_is_an_accent():
    assert _offenders() == []


def test_the_scan_catches_a_bar():
    assert not _is_quiet("border-left", "3px solid var(--primary)")
    assert not _is_quiet("border-inline-start-color", "var(--foreground)")
    assert _is_quiet("border-left", "1px solid var(--border)")
