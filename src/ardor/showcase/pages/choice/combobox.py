"""The Combobox page."""

from __future__ import annotations

from ardor import Button, Combobox, Text

from ...components import demo, page
from ...registry import docs
from .state import ChoiceState

FRAMEWORKS = [
    ("fastapi", "FastAPI", "zap"),
    ("django", "Django"),
    ("flask", "Flask"),
    ("litestar", "Litestar"),
    ("starlette", "Starlette"),
]


STACK = [("python", "Python"), ("rust", "Rust"), ("go", "Go"), ("typescript", "TypeScript"), ("sql", "SQL")]
STATUS = [("open", "Open", "dot:success"), ("review", "In review", "dot:warning"), ("closed", "Closed", "dot:info")]


LANGS = [
    ("Compiled", [("rust", "Rust"), ("go", "Go"), ("cpp", "C++", {"disabled": True})]),
    ("Interpreted", [("python", "Python"), ("ruby", "Ruby")]),
]


def combobox_basic(s):
    yield Combobox(ChoiceState.framework, FRAMEWORKS, label="Framework", placeholder="Pick a framework...")
    yield Text(f"Picked: {s.choice.framework or 'none'}", muted=True, size="sm")


def combobox_multi(s):
    yield Combobox(ChoiceState.stack, STACK, multi=True, label="Languages", placeholder="Search a language...")
    yield Text(f"{len(s.choice.stack)} selected", muted=True, size="sm")


def combobox_dots(s):
    yield Combobox(ChoiceState.status, STATUS, label="Status", placeholder="Filter by status")


def combobox_groups(s):
    langs = [*LANGS, ("Other", [("lua", "Lua")])] if s.choice.more_langs else LANGS
    yield Combobox(ChoiceState.lang, langs, label="Language", placeholder="Search...")
    yield Button(
        "Remove Lua" if s.choice.more_langs else "Add Lua",
        variant="outline",
        size="sm",
        on_click=ChoiceState.toggle_langs,
    )


def combobox_create(s):
    yield Combobox(
        ChoiceState.topics,
        STACK,
        multi=True,
        allow_create=True,
        label="Topics",
        placeholder="Type and create a new one...",
    )
    yield Text(f"Value: {', '.join(s.choice.topics) or 'nothing'}", muted=True, size="sm")


def combobox_loading(s):
    yield Combobox(
        ChoiceState.framework, [] if s.choice.searching else FRAMEWORKS, label="Framework", loading=s.choice.searching
    )
    yield Button(
        "Finish the search" if s.choice.searching else "Search again",
        variant="outline",
        size="sm",
        on_click=ChoiceState.toggle_searching,
    )


def combobox_disabled(s):
    yield Combobox("flask", FRAMEWORKS, label="Framework", disabled=True)


@docs("choice", "Combobox")
def combobox(s):
    yield page(
        "Combobox",
        "A dropdown with a search field: type to filter the options.",
        demo(combobox_basic, "Default", "Each option is `(value, label)`; a third item adds an icon.", width=22),
        demo(combobox_multi, "Several choices", "With `multi=True` the value is a tuple.", width=22),
        demo(combobox_dots, "With a status dot", '`"dot:success"` in the third item paints a dot.', width=22),
        demo(
            combobox_groups,
            "Groups, a disabled option and a changing list",
            "Changing `options` updates the list.",
            width=22,
        ),
        demo(combobox_create, "Create what does not exist", '`allow_create=True` offers "Create “text”".', width=22),
        demo(combobox_loading, "Loading", "`loading=True` puts a spinner in the list.", width=22),
        demo(combobox_disabled, "Disabled", width=22),
        props={
            "target": "The field with the choice (or the tuple, with `multi`).",
            "options": "List of `(value, label)`, with an optional Lucide icon or `dot:<tone>`; "
            '`{"disabled": True}` in the last item and `("Group", [options])`, as in `Select`.',
            "multi": "Allows several choices; the value becomes a tuple.",
            "allow_create": 'With no match, offers "Create “text”" and returns the new text (up to 100 characters).',
            "loading": "Shows a spinner in the list.",
            "placeholder": "Text when nothing is chosen.",
            "label": "Label above the field.",
            "description": "Hint below.",
            "error": "Error message.",
            "on_change": "Handler that receives the choice; replaces the automatic write.",
            "disabled": "Turns the field off.",
        },
    )
