"""DataView form view: fields from the DataFields, checks at Submit, typed values to on_add, catalogue messages."""

from datetime import date

import pytest

from ardor import App, DataField, DataView, State, ViewSpec, label_keys
from ardor import t as t_
from ardor.components.dataview.form import check_draft
from ardor.l10n import L10n, using
from ardor.testing import Tester

PROJECTS = ({"id": 1, "name": "Alpha"}, {"id": 2, "name": "Beta"})
FIELDS = (
    DataField("title", required=True),
    DataField("status", type="select", options=("To do", "Done")),
    DataField("tags", type="multiselect", options=("a", "b")),
    DataField("due", type="date"),
    DataField("hours", type="number"),
    DataField("price", type="money"),
    DataField("done", type="checkbox"),
    DataField("project", type="relation", to=PROJECTS),
    DataField("double", type="formula", formula="hours * 2"),
    DataField("locked", editable=False),
)


class Rows(State):
    added: tuple[dict, ...] = ()

    def add(self, values: dict) -> None:
        self.added = (*self.added, values)


def form_fields_of():
    return [f for f in FIELDS if f.editable and not f.computed]


def field_keys(t: Tester) -> list:
    return [n.key for n in t.find("dv-form").children[0].children if str(n.key).startswith("dvf-")]


def make(**kw) -> Tester:
    def view(s: Rows):
        yield DataView([], FIELDS, views=[ViewSpec("form", **kw)], on_add=Rows.add, key="dv")

    return Tester(App(Rows(), view))


def submit(t: Tester, raw: object) -> None:
    t.send("dv-form", "submit", raw)


def test_form_has_a_control_per_stored_field_and_marks_the_required_ones():
    t = make()
    names = field_keys(t)
    assert names == [
        "dvf-title",
        "dvf-status",
        "dvf-tags",
        "dvf-due",
        "dvf-hours",
        "dvf-price",
        "dvf-done",
        "dvf-project",
    ]
    assert t.find("dvf-title").props["label"] == "Title *"
    assert t.find("dvf-status").props["label"] == "Status"
    assert t.find("dvf-project").kind == "combobox"


def test_view_fields_pick_and_order_the_form():
    t = make(fields=("hours", "title"))
    assert field_keys(t) == ["dvf-hours", "dvf-title"]


def test_submit_sends_typed_values_to_on_add():
    t = make()
    submit(
        t,
        {
            "title": "Write",
            "status": "Done",
            "tags": ["a", "b"],
            "due": "2026-05-04",
            "hours": "2.5",
            "price": "10",
            "done": True,
            "project": 2,
        },
    )
    assert t.state.added == (
        {
            "title": "Write",
            "status": "Done",
            "tags": ("a", "b"),
            "due": date(2026, 5, 4),
            "hours": 2.5,
            "price": 10,
            "done": True,
            "project": 2,
        },
    )


def test_empty_optional_fields_become_none_or_empty_and_the_checkbox_false():
    t = make()
    submit(t, {"title": "x"})
    assert t.state.added == (
        {
            "title": "x",
            "status": None,
            "tags": (),
            "due": None,
            "hours": None,
            "price": None,
            "done": False,
            "project": None,
        },
    )


@pytest.mark.parametrize(
    ("raw", "field", "key"),
    [
        ({}, "title", "dataview.required"),
        ({"title": ""}, "title", "dataview.required"),
        ({"title": "x", "hours": "abc"}, "hours", "dataview.invalid_number"),
        ({"title": "x", "hours": "nan"}, "hours", "dataview.invalid_number"),
        ({"title": "x", "due": "2026-13-40"}, "due", "dataview.invalid_date"),
        ({"title": "x", "status": "Nope"}, "status", "dataview.invalid_choice"),
        ({"title": "x", "tags": ["a", "z"]}, "tags", "dataview.invalid_choice"),
        ({"title": "x", "project": 9}, "project", "dataview.invalid_choice"),
    ],
)
def test_a_field_that_fails_blocks_the_row_and_names_the_message(raw, field, key):
    t = make()
    submit(t, raw)
    assert t.state.added == ()
    with using(L10n.build("en")):
        draft = check_draft(form_fields_of(), raw)
        assert draft.errors[field] == t_(key)
        assert list(draft.errors) == [field]


def test_a_malformed_submit_is_refused():
    t = make()
    for bad in (None, "x", ["title"], {"nope": 1}, {"title": "x" * 20000}):
        submit(t, bad)
    assert t.state.added == ()


def test_a_form_view_needs_on_add_and_the_new_messages_are_in_the_catalogue():
    with pytest.raises(ValueError, match="on_add"):
        DataView([], FIELDS, views=[ViewSpec("form")])
    for key in ("required", "invalid_number", "invalid_date", "invalid_choice", "form_saved", "form_submit"):
        assert f"dataview.{key}" in label_keys()
