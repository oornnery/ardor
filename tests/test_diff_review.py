"""Diff review: hunk buttons and their events, decided hunks, line comments, and `apply_hunks`."""

from typing import Any, cast

import pytest

from ardor import App, Diff, DiffComment, DiffHunk, DiffLine, State, apply_hunks
from ardor.testing import Tester

BEFORE = "a\nb\nc\nd\ne\nf\ng\nh\ni\nj\n"
AFTER = "a\nB\nc\nd\ne\nf\ng\nh\ni\nj\nk\n"  # hunk 0 changes b, hunk 1 adds k at the end


class Review(State):
    hunk: DiffHunk | None = None
    line: DiffLine | None = None
    how: str = ""

    def accept(self, hunk: DiffHunk) -> None:
        self.hunk, self.how = hunk, "accept"

    def reject(self, hunk: DiffHunk) -> None:
        self.hunk, self.how = hunk, "reject"

    def comment(self, line: DiffLine) -> None:
        self.line = line


def show(*args, **kwargs) -> Tester:
    def view(s: Review):
        yield Diff(*args, key="d", **kwargs)

    return Tester(App(Review(), view))


def make(**kwargs) -> Tester:
    return show(BEFORE, AFTER, on_accept=Review.accept, on_reject=Review.reject, on_comment=Review.comment, **kwargs)


def cleaner(event: str):
    clean = make().find("d").events[event].clean
    assert clean is not None
    return clean


def heads(t: Tester) -> list[dict]:
    return [r for r in t.find("d").props["rows"] if r["k"] == "hunk"]


def test_each_hunk_gets_a_header_before_its_lines_with_unified_numbers():
    t = make()
    assert [(h["g"], h["head"]) for h in heads(t)] == [(0, "@@ -2,1 +2,1 @@"), (1, "@@ -10,0 +11,1 @@")]
    kinds = [(r["k"], r.get("g")) for r in t.find("d").props["rows"] if r["k"] in ("hunk", "del", "add")]
    assert kinds == [("hunk", 0), ("del", 0), ("add", 0), ("hunk", 1), ("add", 1)]


def test_a_diff_without_review_options_has_no_hunk_rows_and_no_buttons():
    props = show(BEFORE, AFTER).find("d").props
    assert not [r for r in props["rows"] if r["k"] == "hunk"]
    assert not any(props.get(name) for name in ("accept", "reject", "comment"))


def test_accept_and_reject_hand_the_handler_the_hunk_python_holds():
    t = make()
    t.send("d", "accept", 1)
    assert (t.state.how, t.state.hunk) == ("accept", DiffHunk(1, 10, 0, 11, 1))
    t.send("d", "reject", 0)
    assert (t.state.how, t.state.hunk) == ("reject", DiffHunk(0, 2, 1, 2, 1))


@pytest.mark.parametrize("bad", [2, -1, True, "0", None, [0]])
def test_a_hunk_the_diff_does_not_have_is_refused(bad):
    with pytest.raises(ValueError, match="hunk"):
        cleaner("accept")(bad)


def test_resolved_hunks_say_how_they_were_decided_in_a_dict_or_pairs():
    assert [h["state"] for h in heads(make(resolved={1: "rejected"}))] == [None, "rejected"]
    assert [h["state"] for h in heads(make(resolved=[(0, "accepted")]))] == ["accepted", None]


@pytest.mark.parametrize("bad", [{2: "accepted"}, {0: "maybe"}, {True: "accepted"}, {-1: "rejected"}])
def test_resolved_must_name_a_hunk_and_a_decision(bad):
    with pytest.raises(ValueError, match="Diff"):
        Diff(BEFORE, AFTER, resolved=bad)


def test_resolved_alone_draws_the_hunk_headers():
    assert len(heads(show(BEFORE, AFTER, resolved={0: "accepted"}))) == 2


def test_comment_hands_the_handler_the_side_and_the_file_line():
    t = make()
    t.send("d", "comment", ["old", 10])
    assert t.state.line == DiffLine("old", 10)
    t.send("d", "comment", ["new", 11])
    assert t.state.line == DiffLine("new", 11)


@pytest.mark.parametrize(
    "bad", [["old", 11], ["new", 12], ["new", 0], ["old", True], ["both", 1], ["old"], "old", None, ["old", "1"]]
)
def test_a_line_the_diff_does_not_have_is_refused(bad):
    with pytest.raises(ValueError, match="Diff"):
        cleaner("comment")(bad)


def test_comments_sit_on_the_row_of_their_side_and_line_with_the_text_not_escaped_twice():
    t = make(
        comments=(
            DiffComment("old", 2, "why <b>this</b>?", author="Ana", time="2m"),
            DiffComment("new", 2, "**done**", markdown=True),
            DiffComment("new", 11, "last"),
        )
    )
    by_line = {(r["a"], r["b"]): r["t"] for r in t.find("d").props["rows"] if r.get("t")}
    assert set(by_line) == {(2, None), (None, 2), (None, 11)}
    (note,) = by_line[2, None]
    assert (note["side"], note["author"], note["time"], note["text"]) == ("old", "Ana", "2m", "why <b>this</b>?")
    assert "html" not in note  # the page sets plain text with textContent
    assert by_line[None, 2][0]["html"] == "<p><strong>done</strong></p>"


def test_markdown_comments_are_the_libs_sanitised_html():
    t = make(comments=(DiffComment("new", 2, "<script>x</script> [a](javascript:alert(1))", markdown=True),))
    html = next(r["t"][0]["html"] for r in t.find("d").props["rows"] if r.get("t"))
    assert "<script" not in html
    assert 'href="javascript' not in html


def test_a_commented_context_line_is_not_hidden_in_a_fold():
    plain = Diff(BEFORE, AFTER, context=0).props["rows"]
    kept = Diff(BEFORE, AFTER, context=0, comments=(DiffComment("old", 5, "look"),)).props["rows"]
    assert [r["k"] for r in plain] == ["fold", "del", "add", "fold", "add"]
    assert [r["k"] for r in kept] == ["fold", "del", "add", "fold", "ctx", "fold", "add"]
    assert kept[4]["a"] == 5


@pytest.mark.parametrize(
    "bad",
    [
        DiffComment("old", 11, "x"),
        DiffComment("new", 12, "x"),
        DiffComment("new", 0, "x"),
        DiffComment(cast("Any", "mid"), 1, "x"),
    ],
)
def test_a_comment_on_a_line_the_diff_does_not_have_is_refused(bad):
    with pytest.raises(ValueError, match="Diff"):
        Diff(BEFORE, AFTER, comments=(bad,))


# ---------------------------------------------------------------- apply_hunks


def test_no_hunk_accepted_gives_the_old_text_and_all_of_them_the_new_one():
    assert apply_hunks(BEFORE, AFTER, set()) == BEFORE
    assert apply_hunks(BEFORE, AFTER, {0, 1}) == AFTER


def test_only_the_accepted_hunk_is_applied():
    assert apply_hunks(BEFORE, AFTER, {0}) == BEFORE.replace("b", "B")
    assert apply_hunks(BEFORE, AFTER, {1}) == BEFORE + "k\n"


GAP = "1\n2\n3\n4\n"  # equal lines enough to keep two changes in separate hunks


def test_the_first_and_the_last_line_can_change():
    old, new = f"a\n{GAP}c\n", f"A\n{GAP}C\n"
    assert apply_hunks(old, new, {0}) == f"A\n{GAP}c\n"
    assert apply_hunks(old, new, {1}) == f"a\n{GAP}C\n"


def test_adjacent_changes_are_one_hunk():
    old, new = "a\nb\nc\nd\n", "a\nX\nY\nd\n"
    assert apply_hunks(old, new, set()) == old
    assert apply_hunks(old, new, {0}) == new
    with pytest.raises(ValueError, match="hunk"):
        apply_hunks(old, new, {1})


def test_a_line_whose_break_is_missing_gets_one_when_more_text_follows():
    assert apply_hunks("a\nb", "a\nb\nc\n", {0}) == "a\nb\nc\n"
    assert apply_hunks("a\nb", "a\nb\nc\nd", {0}) == "a\nb\nc\nd"
    old, new = f"a\nb\n{GAP}c", f"a\nB\n{GAP}c\nd\n"
    assert apply_hunks(old, new, {0}) == f"a\nB\n{GAP}c"  # hunk 1 (d) is not accepted: c stays as it was
    assert apply_hunks(old, new, {1}) == f"a\nb\n{GAP}c\nd\n"


def test_empty_files():
    assert apply_hunks("", "a\nb\n", set()) == ""
    assert apply_hunks("", "a\nb\n", {0}) == "a\nb\n"
    assert apply_hunks("a\nb\n", "", set()) == "a\nb\n"
    assert apply_hunks("a\nb\n", "", {0}) == ""
    assert apply_hunks("", "", set()) == ""


def test_line_endings_of_the_text_kept_are_the_old_ones():
    old, new = "a\r\nb\r\n" + GAP.replace("\n", "\r\n") + "d\r\n", f"a\nB\n{GAP}D\n"
    assert apply_hunks(old, new, {0}) == "a\r\nB\n" + GAP.replace("\n", "\r\n") + "d\r\n"


def test_accepting_everything_gives_the_new_text_even_when_only_the_final_break_changed():
    assert apply_hunks("a\nb", "a\nb\n", set()) == "a\nb\n"


@pytest.mark.parametrize("bad", [{5}, {-1}, {True}, {"0"}])
def test_an_accepted_index_that_is_not_a_hunk_is_refused(bad):
    with pytest.raises(ValueError, match="hunk"):
        apply_hunks(BEFORE, AFTER, bad)


def test_hunk_numbers_match_the_component_for_a_big_file():
    lines = [f"{i}\n" for i in range(3000)]
    old = "".join(lines)
    new = "".join("x\n" if i == 100 else "y\n" if i == 2000 else line for i, line in enumerate(lines))
    t = show(old, new, on_accept=Review.accept)
    assert len(heads(t)) == 2
    assert apply_hunks(old, new, {1}) == "".join("y\n" if i == 2000 else line for i, line in enumerate(lines))


def test_changes_a_few_lines_apart_are_one_hunk_and_far_ones_are_two() -> None:
    from ardor.components.diff_review import HUNK_GAP, hunks_of

    old = [f"line {n}" for n in range(30)]
    near = [*old]
    near[5], near[5 + HUNK_GAP + 1] = "a", "b"
    far = [*old]
    far[5], far[5 + HUNK_GAP + 2] = "a", "b"
    assert [(h.old_start, h.old_lines) for h in hunks_of(old, near)] == [(6, HUNK_GAP + 2)]
    assert len(hunks_of(old, far)) == 2


def test_apply_hunks_takes_a_joined_hunk_whole() -> None:
    before = "".join(f"line {n}\n" for n in range(30))
    lines = before.splitlines(True)
    lines[5], lines[7], lines[20] = "a\n", "b\n", "c\n"
    after = "".join(lines)
    only_first = apply_hunks(before, after, {0}).splitlines()
    assert (only_first[5], only_first[7], only_first[20]) == ("a", "b", "line 20")
    assert apply_hunks(before, after, {0, 1}) == after
    assert apply_hunks(before, after, ()) == before
