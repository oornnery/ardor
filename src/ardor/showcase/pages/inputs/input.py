"""The Input page."""

from __future__ import annotations

from ardor import Input, Text, unmask

from ...components import demo, page
from ...registry import docs
from .state import EMAIL, InputsState


def input_basic(s):
    yield Input(s.inputs.name, label="Name", placeholder="Mary Smith")
    yield Text(f"Hello, {s.inputs.name.value or 'visitor'}!", muted=True, size="sm")


def input_error(s):
    email = s.inputs.email.value
    invalid = bool(email) and not EMAIL.match(email)
    yield Input(
        s.inputs.email,
        label="Email",
        type="email",
        placeholder="name@example.com",
        description="We use it only for the receipt.",
        error="That email does not look right." if invalid else None,
    )


def input_types(s):
    yield Input(s.inputs.password, label="Password", type="password", icon="lock")
    yield Input(
        s.inputs.query, type="search", icon="search", placeholder="Search...", on_submit=InputsState.submit_search
    )


def input_extras(s):
    yield Input(s.inputs.city_q, label="City", clearable=True, icon_right="map-pin", autocomplete="off")
    yield Text(f"Value: {s.inputs.city_q.value or '(empty)'}", muted=True, size="sm")


def input_readonly(s):
    yield Input(s.inputs.handle, label="User", readonly=True, description="You can copy it, not edit it.")
    yield Input("", label="Code", max_length=6, placeholder="6 characters at most")


def input_debounce(s):
    yield Input(s.inputs.typed, label="Type fast", debounce=500, on_change=InputsState.typed_changed)
    yield Text(f"Python received {s.inputs.sent} submissions.", muted=True, size="sm")


def input_mask(s):
    yield Input(s.inputs.id_number, label="ID number", mask="000-00-0000", placeholder="000-00-0000", clearable=True)
    yield Input(s.inputs.phone, label="Phone", mask="(000) 000-0000", placeholder="(000) 000-0000")
    yield Input(s.inputs.plate, label="Plate", mask="AAA-0*00", placeholder="ABC-1D23")
    yield Text(f"ID without punctuation: {unmask(s.inputs.id_number.value) or '(empty)'}", muted=True, size="sm")


def input_sizes(s):
    for size in ("sm", "md", "lg"):
        yield Input(s.inputs.name, size=size, placeholder=f'size="{size}"')


def input_disabled(s):
    yield Input("ardor", label="Project", disabled=True)


PROPS = {
    "target": "A `Field` of the state (or a text with `on_change`).",
    "label": "Label above the field.",
    "placeholder": "Placeholder text when the field is empty.",
    "description": "Hint below the field.",
    "error": "Error message; turns the field red.",
    "type": "`text`, `password`, `email`, `search`, `url`, `tel` or `number`.",
    "on_change": "Handler that receives the text; replaces the automatic write.",
    "on_submit": "Handler called on Enter.",
    "icon": "Lucide icon inside the field.",
    "icon_right": "Lucide icon on the right.",
    "clearable": "Shows a × that clears the field.",
    "readonly": "Read-only field: copy, no edit.",
    "max_length": "Maximum characters.",
    "autocomplete": "Browser hint (`email`, `off`...).",
    "mask": (
        '`"000-00-0000"` (`0` digit, `A` letter, `*` anything) or `"cpf"`, `"cnpj"`, '
        '`"phone"` (landline or mobile), `"cpf_cnpj"`, `"cep"`, `"date"`. A tuple of masks, from the shortest '
        "to the longest, uses the first one the text fits. `unmask(text)` strips the punctuation."
    ),
    "debounce": "Milliseconds to wait before sending the text to Python.",
    "size": "`sm`, `md` (default) or `lg`: the heights of `Button`.",
    "disabled": "Turns the field off.",
}


@docs("inputs", "Input")
def input_page(s):
    yield page(
        "Input",
        "A single-line text field. `Input(s.field)` binds to a `Field` of the state: it reads and writes by itself.",
        demo(
            input_basic, "Default", "`Field` is the editable text of the state; `Input` finds it by identity.", width=22
        ),
        demo(
            input_error,
            "With description and error",
            "The error is computed in the view: type an email without an at sign.",
            width=22,
        ),
        demo(
            input_types,
            "Types and icon",
            "`type` changes the keyboard and the behavior; Enter calls `on_submit`.",
            width=22,
        ),
        demo(
            input_extras,
            "Clear and right icon",
            "The × shows when there is text and clears the field, sending the empty value to the state.",
            width=22,
        ),
        demo(input_readonly, "Read-only and limit", width=22),
        demo(
            input_debounce,
            "Debounce",
            "`debounce=500` waits 500 ms without typing; Enter or leaving the field sends at once.",
            width=22,
        ),
        demo(
            input_mask,
            "Mask",
            "`0` digit, `A` letter, `*` anything; the rest is literal. The cursor stays in place "
            "while typing and deleting.",
            width=22,
        ),
        demo(
            input_sizes,
            "Sizes",
            "`size` has the heights of `Button`; the three share one `Field`, so typing in one fills the others.",
            width=22,
        ),
        demo(input_disabled, "Disabled", width=22),
        props=PROPS,
    )
