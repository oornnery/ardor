"""Diff: linhas, pareamento, dobras de linhas iguais, marca dentro da linha e validação."""

import pytest

from ardor import App, Diff, State
from ardor.components import diff as diff_mod
from ardor.components.diff import diff_rows
from ardor.testing import Tester

BEFORE = "a\nb\nc\nd\ne\nf\ng\nh\nvelho valor\ni\n"
AFTER = "a\nb\nc\nd\ne\nf\ng\nh\nnovo valor\ni\n"


def kinds(rows):
    return [r["k"] for r in rows]


def test_numbers_and_signs_for_a_change():
    rows = diff_rows("um\ndois\n", "um\ntrês\nquatro\n")
    assert [(r["k"], r["a"], r["b"]) for r in rows] == [
        ("ctx", 1, 1),
        ("del", 2, None),
        ("add", None, 2),
        ("add", None, 3),
    ]


def test_equal_blocks_are_folded_beyond_context():
    rows = diff_rows(BEFORE, AFTER, context=2)
    assert kinds(rows) == ["fold", "ctx", "ctx", "del", "add", "ctx"]
    fold = rows[0]
    assert (fold["n"], len(fold["rows"]), fold["rows"][0]["a"]) == (6, 6, 1)


def test_context_zero_and_identical_texts():
    assert kinds(diff_rows(BEFORE, AFTER, context=0)) == ["fold", "del", "add", "fold"]
    assert kinds(diff_rows("x\ny\n", "x\ny\n")) == ["fold"]


def test_changed_part_is_marked_inside_the_line():
    rows = diff_rows("cor azul\n", "cor verde\n")
    assert "cor <mark>azul</mark>" in rows[0]["h"]
    assert "cor <mark>verde</mark>" in rows[1]["h"]


def test_mark_keeps_syntax_tags_balanced_and_escapes():
    rows = diff_rows("x = 'a<b'\n", "x = 'a>b'\n", "python")
    html = rows[1]["h"]
    assert "&gt;" in html
    assert "<b" not in html
    assert html.count("<mark>") == html.count("</mark>")
    assert html.count("<span") == html.count("</span>")


def test_no_mark_above_the_size_limit(monkeypatch):
    monkeypatch.setattr(diff_mod, "MAX_INTRALINE_CHARS", 5)
    assert all("<mark>" not in r["h"] for r in diff_rows("cor azul\n", "cor verde\n"))


class Page(State):
    pass


def view(s: Page):
    yield Diff(BEFORE, AFTER, language="python", filename="a.py", mode="split", key="d")


def test_props_reach_the_page():
    props = Tester(App(Page(), view)).find("d").props
    assert (props["added"], props["removed"], props["mode"], props["filename"]) == (1, 1, "split", "a.py")
    assert props["copy"] == AFTER


@pytest.mark.parametrize("bad", [{"mode": "diagonal"}, {"context": -1}, {"context": True}, {"context": "3"}])
def test_invalid_options_raise(bad):
    with pytest.raises(ValueError, match="Diff"):
        Diff("a", "b", **bad)


def test_line_ending_only_change_is_said_in_a_note():
    assert Diff("a\r\nb\r\n", "a\nb\n").props["note"] == "Only the line endings changed (CRLF and LF)"
    assert Diff("a\nb", "a\nb\n").props["note"] == "Only the line break at the end of the file changed"
    assert Diff("a\nb", "a\nc").props.get("note") is None
    assert Diff("a", "a").props.get("note") is None
