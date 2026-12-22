"""BlockEditor: file, pdf, audio, video, bookmark and equation blocks: validation, Markdown and the open event."""

import pytest

from ardor import App, Block, BlockEditor, State, blocks_to_markdown, markdown_to_blocks
from ardor.testing import Tester

DOC = (
    Block("f", "file", name="report.xlsx", size=48_213, src="/data/report.xlsx"),
    Block("p", "pdf", name="Manual.pdf", size=2_000_000, src="https://example.com/manual.pdf"),
    Block("a", "audio", "Interview", src="https://example.com/a.mp3"),
    Block("v", "video", src="https://example.com/v.mp4"),
    Block(
        "k",
        "bookmark",
        name="Example",
        description="A page",
        src="https://example.com/x",
        image="https://example.com/i.png",
    ),
    Block("q", "equation", r"\frac{a}{b} + x^2"),
)
ORDER = [b.id for b in DOC]


class Doc(State):
    doc: tuple[Block, ...] = DOC
    opened: str = ""

    def got(self, blocks: tuple[Block, ...]) -> None:
        self.doc = blocks

    def open(self, block_id: str) -> None:
        self.opened = block_id


def make() -> Tester:
    return Tester(App(Doc(), lambda s: (yield BlockEditor(s.doc, on_change=Doc.got, on_open=Doc.open, key="ed"))))


@pytest.mark.parametrize(
    "bad",
    [
        {"type": "file", "src": "javascript:alert(1)"},
        {"type": "audio", "src": "data:audio/mp3;base64,AAAA"},
        {"type": "video", "src": "http://localhost/v.mp4"},
        {"type": "pdf", "src": "ftp://host/a.pdf"},
        {"type": "bookmark", "src": "/etc/passwd"},
        {"type": "bookmark", "src": "file:///etc/passwd"},
        {"type": "bookmark", "src": "https://example.com", "image": "javascript:x"},
        {"type": "file", "size": -1},
        {"type": "file", "size": True},
        {"type": "file", "name": "a\nb"},
        {"type": "file", "text": "no text on a file"},
        {"type": "bookmark", "text": "no text on a bookmark"},
        {"type": "paragraph", "src": "https://example.com/a.png"},
        {"type": "paragraph", "name": "x"},
        {"type": "file", "description": "x"},
        {"type": "equation", "text": "two\nlines"},
        {"type": "equation", "text": "x", "src": "https://example.com"},
    ],
)
def test_a_media_block_with_a_bad_field_is_refused(bad):
    with pytest.raises(ValueError, match=r"invalid|refused|only|no `text`|takes|`size`|several lines"):
        Block("x", **bad)


def test_the_page_cannot_name_a_new_local_file_but_can_keep_one_the_app_put():
    t = make()
    t.send("ed", "change", {"order": None, "blocks": [{"id": "f", "name": "renamed.xlsx"}]})
    assert t.state.doc[0].name == "renamed.xlsx"
    for value in ("/etc/passwd", "file:///etc/passwd"):
        t.send("ed", "change", {"order": None, "blocks": [{"id": "f", "src": value}]})
    assert t.state.doc[0].src == "/data/report.xlsx"
    new = {"id": "n", "type": "pdf", "src": "/home/me/secret.pdf"}
    t.send("ed", "change", {"order": [*ORDER, "n"], "blocks": [new]})
    assert len(t.state.doc) == len(DOC)
    copy = {"id": "n", "type": "file", "src": "/data/report.xlsx", "name": "copy"}
    t.send("ed", "change", {"order": [*ORDER, "n"], "blocks": [copy]})
    assert t.state.doc[-1].src == "/data/report.xlsx"


def test_open_runs_for_a_file_the_document_holds_and_refuses_the_rest():
    t = make()
    t.send("ed", "open", "f")
    assert t.state.opened == "f"
    for bad in ("zz", "a", "q", 5, None):
        t.send("ed", "open", bad)
    assert t.state.opened == "f"


def test_open_has_no_event_without_a_handler():
    t = Tester(App(Doc(), lambda s: (yield BlockEditor(s.doc, key="ed"))))
    assert "open" not in t.find("ed").to_json().get("on", [])
    assert not t.find("ed").props.get("opens_files")


def test_file_audio_video_and_bookmark_export_as_links_and_equation_as_dollars():
    md = blocks_to_markdown(DOC)
    assert md.split("\n\n") == [
        "[report.xlsx](/data/report.xlsx)",
        "[Manual.pdf](https://example.com/manual.pdf)",
        "[Interview](https://example.com/a.mp3)",
        "[https://example.com/v.mp4](https://example.com/v.mp4)",
        "[Example](https://example.com/x)",
        r"$$ \frac{a}{b} + x^2 $$",
    ]


def test_equation_reads_back_from_markdown():
    back = markdown_to_blocks(blocks_to_markdown(DOC[-1:]))
    assert [(b.type, b.text) for b in back] == [("equation", r"\frac{a}{b} + x^2")]


def test_file_without_address_exports_its_name_only():
    assert blocks_to_markdown((Block("f", "file", name="[draft]"),)) == "draft"
