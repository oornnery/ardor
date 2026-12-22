"""BlockEditor: a pdf, audio or video block with a local file gets a media URL the page can load."""

import pytest

from ardor import App, Block, BlockEditor, State
from ardor.testing import Tester


class Doc(State):
    pass


def media_of(tmp_path, *blocks: Block) -> dict[str, str]:
    t = Tester(App(Doc(), lambda s: (yield BlockEditor(blocks, key="ed")), media=[tmp_path]))
    return t.find("ed").props.get("media", {})


def test_a_local_file_inside_the_media_folder_gets_a_url(tmp_path):
    (tmp_path / "a.pdf").write_bytes(b"%PDF-1.4")
    urls = media_of(
        tmp_path, Block("p", "pdf", src=str(tmp_path / "a.pdf")), Block("q", "pdf", src="https://x.test/a.pdf")
    )
    assert list(urls) == ["p"]
    assert urls["p"].endswith("a.pdf")


def test_a_file_outside_the_folder_or_missing_gets_none(tmp_path):
    assert (
        media_of(tmp_path, Block("p", "audio", src="/etc/hostname"), Block("q", "video", src=str(tmp_path / "no.mp4")))
        == {}
    )


def test_an_image_the_page_sends_must_fit_a_web_request_but_one_the_app_holds_may_be_bigger():
    from ardor.components.blocks.blocks import MAX_HELD_SRC, MAX_IMAGE_BYTES, MAX_SRC
    from ardor.components.blocks.wire import merge
    from ardor.transport.web import MAX_BODY

    assert MAX_IMAGE_BYTES * 4 // 3 < MAX_SRC < MAX_BODY < MAX_HELD_SRC
    held = Block("i", "image", src="data:image/png;base64," + "A" * (MAX_SRC + 10))  # the app may hold it
    doc = (held,)
    assert merge(doc, {"order": None, "blocks": [{"id": "i", "width": 50}]})[0].width == 50  # never resent
    big = {"id": "n", "type": "image", "src": "data:image/png;base64," + "A" * (MAX_SRC + 10)}
    with pytest.raises(ValueError, match="image too large"):
        merge(doc, {"order": ["i", "n"], "blocks": [big]})
    small = {**big, "src": "data:image/png;base64," + "A" * 1000}
    assert len(merge(doc, {"order": ["i", "n"], "blocks": [small]})) == 2
