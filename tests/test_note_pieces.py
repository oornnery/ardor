"""Properties, EmojiPicker, NoteHeader, Breadcrumb menus, TagList, SearchResults and the text helpers of notes."""

from datetime import date

import pytest

from ardor import (
    App,
    Block,
    Breadcrumb,
    DataField,
    EmojiPicker,
    MenuItem,
    NoteHeader,
    Properties,
    Property,
    SearchResults,
    State,
    TagList,
    count_tags,
    search_documents,
    search_snippets,
    text_stats,
)
from ardor.components.emoji.data import EMOJI
from ardor.components.notes.text import WORDS_PER_MINUTE, match_segments
from ardor.testing import Tester
from ardor.tree import iter_nodes

EVIL = "<img src=x onerror=alert(1)>"
FIELDS = (
    Property("title", "Title"),
    Property("pages", "Pages", "number"),
    Property("due", "Due", "date"),
    Property("done", "Done", "checkbox"),
    Property("status", "Status", "select", ("Idea", "Done")),
    Property("labels", "Labels", "multiselect", ("a", "b")),
    Property("owner", "Owner", "person", ("Ana", "Bruno")),
    Property("site", "Site", "url"),
)


class Page(State):
    changed: tuple[tuple[str, object], ...] = ()
    emoji: str = ""
    title: str = ""
    cover: str = ""
    picked: str = ""
    tags: tuple[str, ...] = ()
    opened: str = ""
    added: int = 0

    def set_prop(self, name: str, value: object) -> None:
        self.changed = (*self.changed, (name, value))

    def add(self) -> None:
        self.added += 1

    def pick(self, emoji: str) -> None:
        self.emoji = emoji

    def rename(self, title: str) -> None:
        self.title = title

    def cover_action(self, action: str) -> None:
        self.cover = action

    def crumb(self, where: str) -> None:
        self.picked = where

    def tag(self, tags: tuple[str, ...]) -> None:
        self.tags = tags

    def open(self, page_id: str) -> None:
        self.opened = page_id


def make(view) -> Tester:
    return Tester(App(Page(), lambda s: (yield view(s))))


def walk(node):
    return list(reversed(list(iter_nodes(node))))  # screen order


# ---------------------------------------------------------------- Property


@pytest.mark.parametrize(
    ("name", "raw", "stored"),
    [
        ("title", "hi", "hi"),
        ("pages", "12", 12),
        ("pages", "1.5", 1.5),
        ("pages", "", None),
        ("pages", 7, 7),
        ("due", "2026-07-14", date(2026, 7, 14)),
        ("due", "", None),
        ("done", True, True),
        ("status", "Done", "Done"),
        ("status", "", None),
        ("labels", ["a", "b"], ("a", "b")),
        ("owner", "Ana", "Ana"),
        ("site", "https://example.com/x", "https://example.com/x"),
        ("site", "mailto:a@b.c", "mailto:a@b.c"),
        ("site", "", ""),
    ],
)
def test_property_stores_what_fits_its_type(name, raw, stored):
    prop = next(p for p in FIELDS if p.name == name)
    assert prop.clean(raw) == stored


@pytest.mark.parametrize(
    ("name", "raw", "match"),
    [
        ("title", 5, "invalid text"),
        ("pages", "abc", "could not convert"),
        ("pages", "nan", "invalid number"),
        ("pages", True, "invalid number"),
        ("due", "14/07/2026", "Invalid isoformat"),
        ("due", 5, "invalid date"),
        ("done", "yes", "invalid checkbox"),
        ("status", "Nope", "not an option"),
        ("labels", ["a", "z"], "invalid options"),
        ("labels", ["a", "a"], "invalid options"),
        ("owner", "Eve", "not an option"),
        ("site", "javascript:alert(1)", "a url starts with"),
        ("site", "https://a b", "invalid url"),
        ("site", " https://a.b", "invalid url"),
        ("site", "x" * 3000, "invalid url"),
    ],
)
def test_property_refuses_what_does_not_fit_its_type(name, raw, match):
    prop = next(p for p in FIELDS if p.name == name)
    with pytest.raises(ValueError, match=match):
        prop.clean(raw)


def test_property_read_only_refuses_edits():
    with pytest.raises(ValueError, match="read-only"):
        Property("a", editable=False).clean("x")


@pytest.mark.parametrize("bad", ["color"])
def test_property_needs_a_known_type(bad):
    with pytest.raises(ValueError, match="unknown property type"):
        Property("a", type=bad)


def test_property_needs_options_where_it_picks():
    with pytest.raises(ValueError, match="options"):
        Property("a", type="person")
    with pytest.raises(ValueError, match="Python name"):
        Property("not a name")


def test_property_comes_from_a_data_field_of_the_same_type():
    prop = Property.of(DataField("status", "Status", "select", ("A", "B"), editable=False))
    assert (prop.type, prop.options, prop.editable, prop.title) == ("select", ("A", "B"), False, "Status")
    with pytest.raises(ValueError, match="unknown property type"):
        Property.of(DataField("n", type="money"))


# ---------------------------------------------------------------- Properties


def test_properties_edit_calls_the_handler_with_the_name_and_a_checked_value():
    t = make(lambda s: Properties(FIELDS, {}, Page.set_prop))
    t.send("prop-pages", "change", "42")
    t.send("prop-due", "change", "2026-01-02")
    t.send("prop-done", "change", True)
    t.send("prop-labels", "change", ["b"])
    assert t.state.changed == (
        ("pages", 42),
        ("due", date(2026, 1, 2)),
        ("done", True),
        ("labels", ("b",)),
    )


def test_properties_refuse_values_outside_the_type_or_options():
    t = make(lambda s: Properties(FIELDS, {}, Page.set_prop))
    for key, bad in (("prop-status", "Nope"), ("prop-owner", "Eve"), ("prop-site", "javascript:x"), ("prop-done", 1)):
        t.send(key, "change", bad)
    assert t.state.changed == ()


def test_properties_without_on_change_are_read_only():
    t = make(lambda s: Properties(FIELDS, {"title": "A", "status": "Done", "done": True}))
    assert not any(n.events for n in walk(t.tree))
    assert "A" in t.texts()


def test_properties_show_the_stored_values_and_empty_rows():
    values = {"title": "T", "pages": 3, "due": date(2026, 1, 2), "labels": ("a",), "owner": "Ana"}
    t = make(lambda s: Properties(FIELDS, values, Page.set_prop))
    assert t.find("prop-pages").props["value"] == "3"
    assert t.find("prop-due").props["value"] == "2026-01-02"
    assert t.find("prop-labels").props["value"] == ["a"]
    assert t.find("prop-done").props["checked"] is False


def test_properties_refuse_a_stored_value_that_does_not_fit_and_repeated_names():
    with pytest.raises(ValueError, match="not an option"):
        Properties(FIELDS, {"status": "Nope"})
    with pytest.raises(ValueError, match="different names"):
        Properties([Property("a"), Property("a")], {})


def test_properties_add_button_calls_on_add():
    t = make(lambda s: Properties(FIELDS[:1], {}, Page.set_prop, on_add=Page.add))
    t.click("Add property")
    assert t.state.added == 1


def test_properties_keep_hostile_text_as_plain_data():
    values = {"title": EVIL, "site": "https://example.com/?q=<b>"}
    editable = make(lambda s: Properties(FIELDS, values, Page.set_prop))
    assert editable.find("prop-title").props["value"] == EVIL
    read_only = make(lambda s: Properties(FIELDS, values))
    assert EVIL in read_only.texts()
    assert not [n for n in walk(read_only.tree) if any("html" in k for k in n.props)]


# ---------------------------------------------------------------- EmojiPicker


def test_emoji_picker_pick_writes_only_an_emoji_of_the_set():
    t = make(lambda s: EmojiPicker(s.emoji, on_pick=Page.pick, key="e"))
    panel = next(n for n in walk(t.tree) if n.kind == "emoji-panel")
    t.send(panel, "pick", "😀")
    assert t.state.emoji == "😀"
    for bad in ("x", "😀😀", "<b>", "", 5, None):
        t.send(panel, "pick", bad)
    assert t.state.emoji == "😀"


def test_emoji_picker_trigger_shows_the_current_emoji_and_its_name():
    t = make(lambda s: EmojiPicker("🌍", on_pick=Page.pick, key="e"))
    assert t.find("e").props["trigger_text"] == "🌍"
    assert "globe" in t.find("e").props["tooltip"]


def test_emoji_picker_refuses_a_current_or_recent_value_outside_the_set():
    with pytest.raises(ValueError, match="emoji"):
        EmojiPicker("x")
    with pytest.raises(ValueError, match="emoji"):
        EmojiPicker("", recent=["😀", "nope"])
    with pytest.raises(ValueError, match="recent"):
        EmojiPicker("", recent=list(EMOJI)[:30])


def test_emoji_picker_recent_has_no_repeats_and_the_set_is_single_code_points_with_names():
    panel = EmojiPicker("", recent=["😀", "😀", "🌍"]).children[0]
    assert panel.props["recent"] == ["😀", "🌍"]
    items = [i for g in panel.props["groups"] for i in g["items"]]
    assert 300 <= len(items) == len(EMOJI)
    assert all(len(glyph) == 1 and name for glyph, name in items)


# ---------------------------------------------------------------- NoteHeader


def test_note_header_handlers_make_each_part_editable():
    t = make(
        lambda s: NoteHeader(
            "A", icon="🌍", cover="a.png", on_title=Page.rename, on_icon=Page.pick, on_cover=Page.cover_action
        )
    )
    t.type(next(n for n in walk(t.tree) if n.kind == "input"), "New")
    assert t.state.title == "New"
    t.click("Remove")
    assert t.state.cover == "remove"
    t.click("Change cover")
    assert t.state.cover == "change"
    panel = next(n for n in walk(t.tree) if n.kind == "emoji-panel")
    t.send(panel, "pick", "x")
    assert t.state.emoji == ""
    t.send(panel, "pick", "📚")
    assert t.state.emoji == "📚"


def test_note_header_without_handlers_is_read_only_and_slots_its_children():
    node = NoteHeader("A", Properties([Property("a")], {}), icon="🌍", cover="a.png")
    kinds = [n.kind for n in walk(node)]
    assert not any(n.events for n in walk(node))
    assert "input" not in kinds
    assert "emoji-panel" not in kinds
    assert kinds.index("image") < kinds.index("heading")


def test_note_header_checks_the_title_icon_and_cover():
    with pytest.raises(ValueError, match="title"):
        NoteHeader("x" * 201)
    with pytest.raises(ValueError, match="emoji"):
        NoteHeader("A", icon="not an emoji")
    with pytest.raises(ValueError, match="src refused"):
        NoteHeader("A", cover="http://localhost/x.png")
    with pytest.raises(ValueError, match="src refused"):
        NoteHeader("A", cover="javascript:alert(1)")


def test_note_header_title_is_data_not_html():
    node = NoteHeader(EVIL)
    assert any(n.props.get("text") == EVIL for n in walk(node))
    assert not [n for n in walk(node) if any("html" in k for k in n.props)]


# ---------------------------------------------------------------- Breadcrumb menus


def crumb(s):
    menu = [MenuItem("Ideas", Page.crumb, "ideas"), MenuItem("Retro", Page.crumb, "retro")]
    return Breadcrumb([("Home", "home"), ("Notes", "notes", menu), ("Now", "now")], on_click=Page.crumb, key="crumb")


def test_breadcrumb_item_menu_runs_its_item_handler_with_the_value():
    t = make(crumb)
    items = t.find("crumb").props["items"]
    assert len(items[0]) == 2
    assert [m["text"] for m in items[1][2]] == ["Ideas", "Retro"]
    assert len(items[2]) == 2
    event = next(e for e in t.find("crumb").events if e.startswith("item:1:"))
    t.send("crumb", event)
    assert t.state.picked in {"ideas", "retro"}
    t.send("crumb", "click", "home")
    assert t.state.picked == "home"


def test_breadcrumb_without_menus_keeps_the_old_shape():
    node = Breadcrumb([("A", 1), ("B", 2)])
    assert node.props["items"] == [["A", 1], ["B", 2]]
    assert not [e for e in node.events if e.startswith("item")]


def test_breadcrumb_menu_text_is_data_not_html():
    node = Breadcrumb([("A", 1, [MenuItem(EVIL)]), ("B", 2)])
    assert node.props["items"][0][2][0]["text"] == EVIL


# ---------------------------------------------------------------- TagList and count_tags


def test_count_tags_counts_items_once_per_tag_most_used_first():
    assert count_tags([("a", "b"), ("a", "a"), ("c",), ("a",)]) == (("a", 3), ("b", 1), ("c", 1))
    assert count_tags([]) == ()


def test_taglist_click_toggles_and_keeps_the_pick_order():
    t = make(lambda s: TagList([("python", 4), ("ui", 2)], s.tags, Page.tag))
    t.send("tag-ui", "change", True)
    t.send("tag-python", "change", True)
    assert t.state.tags == ("ui", "python")
    t.send("tag-ui", "change", False)
    assert t.state.tags == ("python",)
    t.send("tag-ui", "change", "yes")
    assert t.state.tags == ("python",)


def test_taglist_sorts_by_count_then_name_or_by_name():
    tags = [("b", 1), ("a", 1), ("c", 5)]
    by_count = [n.props["label"] for n in TagList(tags, (), Page.tag).children]
    by_name = [n.props["label"] for n in TagList(tags, (), Page.tag, sort="name").children]
    assert by_count == ["c 5", "a 1", "b 1"]
    assert by_name == ["a 1", "b 1", "c 5"]


@pytest.mark.parametrize(
    "bad",
    [[("a", -1)], [("a", True)], [("a", 1), ("a", 2)], [("", 1)], [("a" * 65, 1)], [("a",)], [(5, 1)]],
)
def test_taglist_refuses_bad_tags(bad):
    with pytest.raises(ValueError, match="TagList"):
        TagList(bad)


@pytest.mark.parametrize("bad_sort", ["size"])
def test_taglist_selected_must_be_listed_and_sort_known(bad_sort):
    with pytest.raises(ValueError, match="not a listed tag"):
        TagList([("a", 1)], ("b",))
    with pytest.raises(ValueError, match="sort"):
        TagList([("a", 1)], sort=bad_sort)


def test_taglist_read_only_is_badges_and_hostile_names_stay_text():
    node = TagList([(EVIL, 1)], (EVIL,))
    (badge,) = node.children
    assert badge.kind == "badge"
    assert badge.props["text"] == f"{EVIL} 1"
    assert not badge.events


# ---------------------------------------------------------------- search helpers


def test_search_snippets_cut_around_each_match_and_mark_cut_edges():
    text = "alpha " * 30 + "NEEDLE" + " beta" * 30
    (snippet,) = search_snippets(text, "needle", radius=12)
    assert "NEEDLE" in snippet
    assert snippet.startswith("…")
    assert snippet.endswith("…")
    assert len(snippet) < 50


def test_search_snippets_merge_near_matches_and_cap_the_count():
    near = "one two three"
    assert len(search_snippets(near, "one three", radius=60)) == 1
    far = " x" * 100
    text = "hit" + far + "hit" + far + "hit" + far + "hit"
    assert len(search_snippets(text, "hit", radius=5)) == 3
    assert len(search_snippets(text, "hit", radius=5, limit=2)) == 2
    assert search_snippets(text, "hit", radius=5, limit=9)[-1].endswith("hit")


def test_search_snippets_do_not_cut_a_word_and_match_any_query_word():
    text = "supercalifragilistic words around the needle and more words after it, to cut"
    (snippet,) = search_snippets(text, "zzz needle", radius=18)
    assert "needle" in snippet
    assert not snippet.strip("…").startswith("alifragilistic")


def test_search_snippets_with_no_match_or_no_query_are_empty():
    assert search_snippets("abc", "z") == ()
    assert search_snippets("abc", "   ") == ()
    assert search_snippets("", "a") == ()


def test_search_snippets_treat_the_query_as_text_not_a_pattern():
    assert search_snippets("a.c abc", ".*") == ()
    assert search_snippets("cost (5)", "(5)")


def test_search_snippets_refuse_bad_sizes():
    with pytest.raises(ValueError, match="radius"):
        search_snippets("a", "a", radius=-1)
    with pytest.raises(ValueError, match="limit"):
        search_snippets("a", "a", limit=0)


def test_match_segments_join_back_to_the_text_and_are_case_insensitive():
    text = "The Sea and the sea"
    parts = match_segments(text, "SEA the")
    assert "".join(p for p, _ in parts) == text
    assert [p for p, hit in parts if hit] == ["The", "Sea", "the", "sea"]


DOCS = {
    "a": (Block("1", "h1", "Garden"), Block("2", "paragraph", "The hat and the **hat** rack. Hat!")),
    "b": (Block("3", "h1", "Hat shop"), Block("4", "paragraph", "Sells one thing.")),
    "c": (Block("5", "h1", "Sea"), Block("6", "paragraph", "A [hat](page:a) at sea.")),
    "d": (Block("7", "h1", "Nothing"),),
}


def test_search_documents_ranks_title_matches_first_then_the_number_of_matches():
    got = search_documents(DOCS, "hat")
    assert [page for page, _, _ in got] == ["b", "a", "c"]
    assert got[1][1] == "Garden"
    assert got[0][2] == ()  # matched only in the title


def test_search_documents_strip_marks_and_use_titles_when_given():
    got = search_documents(DOCS, "hat", titles={"a": "My garden"})
    assert {p: t for p, t, _ in got}["a"] == "My garden"
    snippets = {p: s for p, _, s in got}["a"]
    assert snippets == ("The hat and the hat rack. Hat!",)
    assert search_documents(DOCS, "") == ()
    assert search_documents(DOCS, "zebra") == ()


# ---------------------------------------------------------------- text_stats


def test_text_stats_counts_words_characters_and_reading_minutes():
    assert text_stats("") == (0, 0, 0)
    assert text_stats("one two\nthree") == (3, 12, 1)
    assert text_stats("word " * WORDS_PER_MINUTE)[2] == 1
    assert text_stats("word " * (WORDS_PER_MINUTE + 1))[2] == 2


def test_text_stats_over_blocks_ignore_marks_and_dividers():
    blocks = (
        Block("a", "h1", "Two words"),
        Block("b", "paragraph", "**bold** and [a link](https://example.com)"),
        Block("c", "divider"),
        Block("d", "table", rows=(("x", "y"), ("z", "w"))),
    )
    assert text_stats(blocks) == (2 + 4 + 4, 9 + 15 + 3 + 3, 1)


# ---------------------------------------------------------------- SearchResults


def results_view(s):
    results = [("a", "Garden hat", ["a hat here", "no match"]), ("b", "Other", ["x"])]
    return SearchResults(results, "hat", Page.open, key="r")


def test_search_results_open_only_a_listed_id():
    t = make(results_view)
    t.send("r", "open", "a")
    assert t.state.opened == "a"
    for bad in ("c", "../a", 1, None):
        t.send("r", "open", bad)
    assert t.state.opened == "a"


def test_search_results_mark_every_match_in_titles_and_snippets():
    (first, _) = make(results_view).find("r").props["items"]
    assert first["title"] == [["Garden ", False], ["hat", True]]
    assert first["snippets"][0] == [["a ", False], ["hat", True], [" here", False]]
    assert first["snippets"][1] == [["no match", False]]


def test_search_results_keep_hostile_text_and_queries_as_plain_text():
    node = SearchResults([("a", EVIL, [f"x {EVIL} y"])], "<img x")
    (row,) = node.props["items"]
    assert "".join(p for p, _ in row["title"]) == EVIL
    assert "<img" in [p for p, hit in row["title"] if hit]
    assert "".join(p for p, _ in row["snippets"][0]) == f"x {EVIL} y"
    assert not any("html" in k for k in node.props)


@pytest.mark.parametrize(
    "results",
    [
        [("a", "t", [])] * 2,
        [("", "t", [])],
        [("a", 5, [])],
        [("a", "t", ["x" * 401])],
        [("a", "t", ["s"] * 6)],
        [("a", "t")],
        [("a" * 65, "t", [])],
    ],
)
def test_search_results_refuse_bad_results(results):
    with pytest.raises(ValueError, match="SearchResults"):
        SearchResults(results, "q")


def test_search_results_with_no_results_is_empty():
    assert SearchResults([], "q").props["items"] == []
