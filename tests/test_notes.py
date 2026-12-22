"""Outline, Backlinks, link_graph and the page preview of BlockEditor."""

import pytest

from ardor import (
    App,
    Backlinks,
    Block,
    BlockEditor,
    Graph,
    Markdown,
    Outline,
    State,
    backlinks,
    block_outline,
    link_graph,
    markdown_outline,
)
from ardor.testing import Tester

DOCS = {
    "home": (Block("a", "h1", "Home"), Block("b", "paragraph", "See [Roadmap](page:roadmap) and [Ideas](page:ideas).")),
    "roadmap": (
        Block("c", "h1", "Roadmap"),
        Block("d", "paragraph", "Back to [**Home**](page:home), again [Home](page:home)."),
    ),
    "ideas": (Block("e", "h2", "Loose ideas"), Block("f", "paragraph", "Nothing links anywhere [x](page:ghost).")),
}
TEXT = "# Guide\n\nintro\n\n## Setup & go\n\n```\n# not a heading\n```\n\n### Setup & go\n\n## <b>Tags</b>\n"


class Wiki(State):
    opened: str = ""
    picked: str = ""

    def open(self, page_id: str) -> None:
        self.opened = page_id

    def pick(self, item: str) -> None:
        self.picked = item


# ---------------------------------------------------------------- markdown_outline


def test_markdown_outline_ids_match_the_ids_markdown_gives_its_headings():
    items = markdown_outline(TEXT)
    assert [(lv, tx) for lv, tx, _ in items] == [(1, "Guide"), (2, "Setup & go"), (3, "Setup & go"), (2, "<b>Tags</b>")]
    html = Markdown(TEXT).props["html"]
    for level, _, ident in items:
        assert f'<h{level} id="{ident}">' in html
    assert len({i for *_, i in items}) == len(items)  # the repeated title got its own id


def test_markdown_headings_in_code_and_user_text_are_not_outline_items_or_markup():
    html = Markdown(TEXT).props["html"]
    assert "<b>" not in html
    assert not any("not a heading" in tx for _, tx, _ in markdown_outline(TEXT))


# ---------------------------------------------------------------- backlinks and link_graph


def test_backlinks_lists_each_linking_page_once_with_the_text_of_the_block():
    assert backlinks(DOCS, "home") == (("roadmap", "Back to Home, again Home."),)
    assert backlinks(DOCS, "roadmap") == (("home", "See Roadmap and Ideas."),)
    assert backlinks(DOCS, "nobody") == ()


def test_backlinks_snippet_is_capped():
    long = {"a": (Block("x", "paragraph", "[b](page:b) " + "word " * 100),), "b": ()}
    ((_, snippet),) = backlinks(long, "b")
    assert len(snippet) <= 160
    assert snippet.endswith("…")


def test_backlinks_refuses_a_page_id_that_cannot_be_linked():
    with pytest.raises(ValueError, match="invalid page id"):
        backlinks({"a b": ()}, "x")


def test_link_graph_has_a_node_per_page_and_an_edge_per_pair_without_loops_or_unknown_pages():
    nodes, edges = link_graph(DOCS)
    assert [(n.id, n.label) for n in nodes] == [("home", "Home"), ("roadmap", "Roadmap"), ("ideas", "Loose ideas")]
    assert {frozenset(e) for e in edges} == {frozenset(("home", "roadmap")), frozenset(("home", "ideas"))}
    assert len(edges) == 2
    more, _ = link_graph({**DOCS, "x": (Block("z", "paragraph", "[h](page:home)"),)})
    assert next(n for n in more if n.id == "home").size > next(n for n in nodes if n.id == "home").size
    Graph(nodes, edges)  # the shape Graph takes


# ---------------------------------------------------------------- Outline


def make_outline() -> Tester:
    items = block_outline(DOCS["home"] + DOCS["ideas"])
    return Tester(App(Wiki(), lambda s: (yield Outline(items, on_select=Wiki.pick, target="doc", key="toc"))))


def test_outline_select_runs_only_for_a_listed_item():
    t = make_outline()
    t.send("toc", "select", "e")
    assert t.state.picked == "e"
    for bad in ("zzz", 3, None):  # the session logs the refusal and runs no handler
        t.send("toc", "select", bad)
    assert t.state.picked == "e"


@pytest.mark.parametrize(
    "items",
    [
        [(0, "a", "x")],
        [(7, "a", "x")],
        [(True, "a", "x")],
        [(1, "a", "")],
        [(1, "a")],
        [(1, "a", "x"), (2, "b", "x")],
        [(1, 5, "x")],
        [(1, "t" * 201, "x")],
    ],
)
def test_outline_refuses_bad_items(items):
    with pytest.raises(ValueError, match="Outline"):
        Outline(items)


def test_outline_active_must_be_an_item():
    with pytest.raises(ValueError, match="active"):
        Outline([(1, "a", "x")], active="y")


def test_outline_keeps_hostile_titles_as_data():
    node = Outline([(1, "<img src=x onerror=alert(1)>", "x")])
    assert node.props["items"] == [[1, "<img src=x onerror=alert(1)>", "x"]]  # the page sets textContent


# ---------------------------------------------------------------- Backlinks


def make_backlinks(pages, titles=None) -> Tester:
    return Tester(
        App(Wiki(), lambda s: (yield Backlinks(pages, "roadmap", titles=titles, on_open=Wiki.open, key="bl")))
    )


def test_backlinks_component_highlights_the_title_and_opens_only_listed_pages():
    t = make_backlinks(backlinks(DOCS, "roadmap"), {"home": "Home page", "roadmap": "Roadmap"})
    (row,) = t.find("bl").props["items"]
    assert row == {
        "id": "home",
        "title": "Home page",
        "before": "See ",
        "hit": "Roadmap",
        "after": " and Ideas.",
    }
    t.send("bl", "open", "home")
    assert t.state.opened == "home"
    for bad in ("ideas", "../x", 1):
        t.send("bl", "open", bad)
    assert t.state.opened == "home"


def test_backlinks_component_escapes_nothing_itself_and_keeps_hostile_text_as_data():
    evil = "<script>alert(1)</script>"
    node = Backlinks((("a", evil),), "x", titles={"a": evil})
    (row,) = node.props["items"]
    assert row["title"] == row["before"] == evil
    assert row["hit"] == ""


@pytest.mark.parametrize(
    "pages",
    [[("a b", "x")], [("a",)], [("a", 5)], [("a", "x" * 161)]],
)
def test_backlinks_component_refuses_bad_pages(pages):
    with pytest.raises(ValueError, match="Backlinks"):
        Backlinks(pages, "x")


def test_backlinks_merges_a_page_listed_twice_and_keeps_the_first():
    items = Backlinks([("a", "first"), ("b", "other"), ("a", "second")], "x").props["items"]
    assert [(i["id"], i["before"]) for i in items] == [("a", "first"), ("b", "other")]


def test_backlinks_with_no_pages_is_empty():
    assert Backlinks((), "x").props["items"] == []


# ---------------------------------------------------------------- page preview


def preview_of(previews, doc=DOCS["home"]):
    return BlockEditor(doc, previews=previews).props.get("previews")


def test_preview_only_exists_for_pages_the_document_links_to():
    got = preview_of({"roadmap": "# Roadmap\n\nsoon", "elsewhere": "secret", "home": "self"})
    assert set(got) == {"roadmap"}
    assert "<h1" in got["roadmap"]


def test_preview_is_escaped_and_capped():
    got = preview_of({"roadmap": "<img src=x onerror=alert(1)> " + "x" * 5000, "ideas": "[a](javascript:alert(1))"})
    assert "<img" not in got["roadmap"]
    assert len(got["roadmap"]) < 1_200
    assert "href" not in got["ideas"]  # a link that is not http, https or mailto stays text


def test_no_preview_without_links_and_a_bad_one_raises():
    assert preview_of({"roadmap": "x"}, (Block("a", "paragraph", "plain"),)) is None
    with pytest.raises(ValueError, match="previews"):
        preview_of({"roadmap": 5})
