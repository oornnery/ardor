"""MarkdownEditor: text and mode validation, the preview made in Python, read-only and the change handler."""

import pytest

from ardor import App, MarkdownEditor, State
from ardor.components.md_editor import MAX_MARKDOWN, MODES
from ardor.testing import Tester


class Notes(State):
    text: str = "# Title\n\nSome **bold** text."
    mode: str = "live"
    seen: tuple[str, ...] = ()
    picked: str = ""

    def keep(self, text: str) -> None:
        self.seen = (*self.seen, text)

    def pick(self, mode: str) -> None:
        self.picked = mode


def make(view) -> Tester:
    return Tester(App(Notes(), lambda s: (yield view(s))))


def editor(**kwargs):
    return lambda s: MarkdownEditor(Notes.text, key="md", **kwargs)


def test_text_goes_into_the_state_when_it_fits():
    t = make(editor())
    t.send("md", "change", "new *text*")
    assert t.state.text == "new *text*"


@pytest.mark.parametrize("bad", [5, None, ["a"], "x" * (MAX_MARKDOWN + 1)])
def test_text_that_is_not_a_string_or_too_long_is_refused(bad):
    t = make(editor())
    t.send("md", "change", bad)
    assert t.state.text.startswith("# Title")


def test_text_of_exactly_the_limit_is_accepted():
    t = make(editor())
    t.send("md", "change", "x" * MAX_MARKDOWN)
    assert len(t.state.text) == MAX_MARKDOWN


def test_text_longer_than_the_limit_in_the_state_raises():
    with pytest.raises(ValueError, match="limited"):
        MarkdownEditor("x" * (MAX_MARKDOWN + 1))


@pytest.mark.parametrize("mode", MODES)
def test_every_mode_is_accepted_and_reaches_the_page(mode):
    assert MarkdownEditor("a", mode=mode).props["mode"] == mode


@pytest.mark.parametrize("bad", ["wysiwyg", "", None, 3])
def test_unknown_mode_raises(bad):
    with pytest.raises(ValueError, match="mode"):
        MarkdownEditor("a", mode=bad)


def test_mode_picked_in_the_toolbar_reaches_the_handler_and_unknown_ones_are_refused():
    t = make(editor(on_mode=Notes.pick))
    t.send("md", "mode", "split")
    assert t.state.picked == "split"
    t.send("md", "mode", "nope")
    assert t.state.picked == "split"


def test_mode_field_is_written_by_the_toolbar():
    t = make(lambda s: MarkdownEditor(Notes.text, mode=Notes.mode, key="md"))
    t.send("md", "mode", "source")
    assert t.state.mode == "source"
    assert t.find("md").props["mode"] == "source"


def test_preview_is_rendered_for_the_views_that_show_it():
    props = MarkdownEditor("# Hi\n\n**x**", mode="split").props
    assert '<h1 id="md-hi">Hi</h1>' in props["html"]
    assert "<strong>x</strong>" in props["html"]
    assert MarkdownEditor("# Hi", mode="preview").props["html"].startswith("<h1")


def test_preview_is_skipped_when_the_mode_is_live_and_the_state_owns_the_mode():
    assert MarkdownEditor("# Hi", mode="live", on_mode=Notes.pick).props["html"] == ""
    assert MarkdownEditor("# Hi", mode="source", on_mode=Notes.pick).props["html"] == ""
    assert MarkdownEditor("# Hi", mode="live").props["html"].startswith("<h1")  # the page may switch by itself


def test_script_in_the_source_never_becomes_an_element():
    evil = "<script>alert(1)</script> <img src=x onerror=alert(1)> [x](javascript:alert(1))"
    html = MarkdownEditor(evil, mode="split").props["html"]
    assert "<script" not in html
    assert "<img" not in html
    assert "href" not in html
    assert "&lt;script&gt;" in html


def test_preview_follows_the_text_after_a_change():
    t = make(editor(mode="preview"))
    t.send("md", "change", "## Changed")
    assert t.find("md").props["html"] == '<h2 id="md-changed">Changed</h2>'


def test_readonly_has_no_change_event_and_keeps_the_text():
    t = make(editor(readonly=True))
    node = t.find("md")
    assert node.props["readonly"] is True
    assert "change" not in node.events
    with pytest.raises(LookupError):
        t.send("md", "change", "hacked")
    assert t.state.text.startswith("# Title")


def test_on_change_gets_the_checked_text_and_replaces_the_field_write():
    t = make(editor(on_change=Notes.keep))
    t.send("md", "change", "kept")
    t.send("md", "change", 7)
    t.send("md", "change", "y" * (MAX_MARKDOWN + 1))
    assert t.state.seen == ("kept",)
    assert t.state.text.startswith("# Title")


def test_height_is_a_length_and_the_toolbar_flag_reaches_the_page():
    props = MarkdownEditor("", height=300, toolbar=False).props
    assert props["height"] == "300px"
    assert props["toolbar"] is False
    assert MarkdownEditor("", height="20rem").props["height"] == "20rem"
    with pytest.raises(ValueError, match="height"):
        MarkdownEditor("", height="tall")
