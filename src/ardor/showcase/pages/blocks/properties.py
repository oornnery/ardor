"""The Properties page."""

from __future__ import annotations

from ardor import Properties, Text

from ...components import demo, page
from ...registry import docs
from .note.samples import FIELDS
from .note.state import NoteState


def properties_editable(s):
    yield Properties(FIELDS, dict(s.note.values), NoteState.set_prop, key="props")
    yield Text(
        f"Status: {dict(s.note.values)['status']}. Budget: {dict(s.note.values)['budget']}.", muted=True, size="sm"
    )


def properties_read_only(s):
    yield Properties(FIELDS, dict(s.note.values))


def properties_add(s):
    yield Properties(FIELDS[:3], dict(s.note.values), NoteState.set_prop, on_add=NoteState.add_prop, key="props-add")
    yield Text(f'"Add property" clicked {s.note.added} times.', muted=True, size="sm")


@docs("blocks", "Properties")
def properties_page(s):
    yield page(
        "Properties",
        "Typed key/value rows for the top of a note: an icon, a label and an editor that fits the type. It is made "
        "of the form components, so each editor has their keyboard and look.",
        demo(
            properties_editable,
            "Editable",
            "Type, pick a date, tick the box. Each edit calls `on_change(state, name, value)` with the value already "
            "checked against the field.",
            width=32,
        ),
        demo(properties_read_only, "Read only", "With no `on_change` the same rows are shown, not edited.", width=32),
        demo(
            properties_add,
            "Add property",
            "`on_add` adds a button under the rows; the app decides what it does.",
            width=32,
        ),
        props={
            "fields": "`Property` items, or a `DataField` of the same types: text, number, date, checkbox, select, "
            "multiselect (and `person` and `url`, which only a `Property` has). Names are unique.",
            "values": "Maps a field name to its value. A date is a `datetime.date`, a multiselect a tuple.",
            "on_change": "Handler `(state, name, value)`; the value is checked against the type and options.",
            "on_add": 'Handler `(state)` for the "Add property" button; the button shows only with it.',
            "add_label": "Text of that button.",
        },
        also=("Property",),
    )
