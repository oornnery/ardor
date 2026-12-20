"""Inputs: Input, TextArea, Number, InputGroup, Checkbox, RadioGroup, Switch, Select, Slider, Fieldset and Form."""

from __future__ import annotations

import re

from ardor import (
    Button,
    Checkbox,
    Column,
    Field,
    Fieldset,
    Form,
    Input,
    InputGroup,
    Kbd,
    Number,
    RadioGroup,
    Row,
    Select,
    Slider,
    State,
    Switch,
    Text,
    TextArea,
    copy,
    toast,
    unmask,
)

from ..kit import demo, page
from ..registry import docs

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
BIO_LIMIT = 120
FOODS = [
    ("Fruits", [("apple", "Apple"), ("pear", "Pear"), ("fig", "Fig", {"disabled": True})]),
    ("Vegetables", [("carrot", "Carrot"), ("beet", "Beet")]),
    ("Ungrouped", [("rice", "Rice")]),
]
CITIES = [
    ("ny", "New York"),
    ("la", "Los Angeles"),
    ("chi", "Chicago"),
    ("hou", "Houston"),
    ("phx", "Phoenix"),
    ("phi", "Philadelphia"),
    ("sa", "San Antonio"),
    ("sd", "San Diego"),
    ("dal", "Dallas"),
    ("sj", "San Jose"),
]


class InputsState(State):
    name: Field = Field()
    id_number: Field = Field()
    phone: Field = Field()
    plate: Field = Field()
    search: Field = Field()
    email: Field = Field()
    password: Field = Field()
    typed: Field = Field()
    city_q: Field = Field("New York")
    handle: Field = Field("@ardor")
    group_typed: Field = Field()
    group_sent: int = 0
    sent: int = 0
    submitted: str = ""
    bio: Field = Field()
    notes: Field = Field()
    qty: int = 1
    price: float = 9.5
    site: Field = Field("ardor.dev")
    query: Field = Field()
    token: Field = Field("ard_live_4f9c2a")
    option_a: bool = True
    option_b: bool = False
    option_c: bool = False
    terms: bool = False
    plan: str = "pro"
    shipping: str = "standard"
    airplane: bool = False
    radio_h: str = "m"
    plan_desc: str = "pro"
    level: int = 60
    bubble_span: tuple[int, int] = (25, 75)
    vertical: int = 50
    updates: bool = True
    marketing: bool = False
    country: str | None = None
    status: str = "ok"
    food: str | None = None
    city_pick: str | None = None
    all_cities: bool = False
    volume: int = 40
    span: tuple[int, int] = (20, 70)
    temperature: float = 21.5
    street: Field = Field()
    city: Field = Field()
    zip: Field = Field()
    f_name: Field = Field()
    f_email: Field = Field()
    f_name_error: str = ""
    f_email_error: str = ""
    f_done: bool = False

    def typed_changed(self, text: str) -> None:
        self.typed = Field(text)
        self.sent += 1

    def group_changed(self, text: str) -> None:
        self.group_typed = Field(text)
        self.group_sent += 1

    def toggle_cities(self) -> None:
        self.all_cities = not self.all_cities
        if not self.all_cities and self.city_pick not in dict(CITIES[:3]):
            self.city_pick = None

    def submit_search(self) -> None:
        toast("Searching", description=self.search.value or "everything")

    def copy_token(self) -> None:
        copy(self.token.value)
        toast("Token copied")

    def accept_terms(self) -> None:
        toast("Terms accepted", tone="success")

    def set_all(self, checked: bool) -> None:
        self.option_a = self.option_b = self.option_c = checked

    def submit_form(self) -> None:
        name, email = self.f_name.value.strip(), self.f_email.value.strip()
        self.f_name_error = "" if len(name.split()) >= 2 else "Enter first and last name."
        self.f_email_error = "" if EMAIL.match(email) else "Enter a valid email, like name@example.com."
        self.f_done = not (self.f_name_error or self.f_email_error)
        if self.f_done:
            toast("Sign-up sent", tone="success", description=name)

    def reset_form(self) -> None:
        self.f_name, self.f_email = Field(), Field()
        self.f_name_error = self.f_email_error = ""
        self.f_done = False


# ---------------------------------------------------------------- Input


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


def input_disabled(s):
    yield Input("ardor", label="Project", disabled=True)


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
        demo(input_disabled, "Disabled", width=22),
        props={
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
            "disabled": "Turns the field off.",
        },
    )


# ---------------------------------------------------------------- TextArea


def textarea_basic(s):
    yield TextArea(s.inputs.notes, label="Notes", placeholder="Write here...", rows=4)
    words = len(s.inputs.notes.value.split())
    yield Text(f"{words} words, {len(s.inputs.notes.value)} characters", muted=True, size="sm")


def textarea_limit(s):
    size = len(s.inputs.bio.value)
    yield TextArea(
        s.inputs.bio,
        label="Bio",
        description=f"{size} of {BIO_LIMIT} characters",
        error="Over the limit." if size > BIO_LIMIT else None,
        rows=3,
    )


def textarea_grow(s):
    yield TextArea("This box grows with the text. Write more lines.", label="Grows by itself", auto_grow=True, rows=2)


def textarea_disabled(s):
    yield TextArea("Read-only for now.", label="Comment", disabled=True, rows=2)


@docs("inputs", "TextArea")
def textarea(s):
    yield page(
        "TextArea",
        "Multi-line text. Works like `Input`, with `rows` and `auto_grow`.",
        demo(textarea_basic, "Default", width=26),
        demo(
            textarea_limit,
            "Counter and error",
            "Count the characters in the view and show them in `description`.",
            width=26,
        ),
        demo(textarea_grow, "Grows with the text", width=26),
        demo(textarea_disabled, "Disabled", width=26),
        props={
            "target": "A `Field` of the state.",
            "label": "Label above the field.",
            "placeholder": "Supporting text.",
            "description": "Hint below the field.",
            "error": "Error message.",
            "rows": "Visible rows.",
            "auto_grow": "Grows with the text.",
            "debounce": "Milliseconds to wait before sending the text.",
            "disabled": "Turns the field off.",
        },
    )


# ---------------------------------------------------------------- Number


def number_basic(s):
    yield Number(InputsState.qty, min=1, max=10, label="Quantity")
    yield Text(f"Total: ${s.inputs.qty * 29:.2f}", muted=True, size="sm")


def number_step(s):
    yield Number(InputsState.price, min=0, step=0.5, label="Price ($)", description="Half-dollar step.")


def number_disabled(s):
    yield Number(3, label="Seats", disabled=True)


@docs("inputs", "Number")
def number(s):
    yield page(
        "Number",
        "A number with minimum, maximum and step. An integer step returns `int`, a fractional one returns `float`.",
        demo(
            number_basic,
            "Default",
            "A value outside `min` and `max` is rejected before it reaches the state.",
            width=18,
        ),
        demo(number_step, "Fractional step", width=18),
        demo(number_disabled, "Disabled", width=18),
        props={
            "target": "A numeric field of the state.",
            "min": "Smallest accepted value.",
            "max": "Largest accepted value.",
            "step": "Arrow step; an integer returns `int`.",
            "label": "Label above the field.",
            "description": "Hint below.",
            "error": "Error message.",
            "disabled": "Turns the field off.",
        },
    )


# ---------------------------------------------------------------- InputGroup


def group_url(s):
    yield InputGroup(s.inputs.site, start="https://", label="Site address")
    yield Text(f"https://{s.inputs.site.value}", muted=True, size="sm", truncate=True)


def group_search(s):
    yield InputGroup(s.inputs.query, icon="search", placeholder="Search...", end=Kbd("/"))


def group_copy(s):
    yield InputGroup(
        s.inputs.token,
        label="API key",
        end=Button("Copy", variant="ghost", size="sm", icon="copy", on_click=InputsState.copy_token),
    )


def group_debounce(s):
    yield InputGroup(
        s.inputs.group_typed,
        icon="search",
        placeholder="Type fast",
        debounce=500,
        on_change=InputsState.group_changed,
    )
    yield Text(f"Python received {s.inputs.group_sent} submissions.", muted=True, size="sm")


def group_disabled(s):
    yield InputGroup("ardor", icon="user", end="@ardor.dev", disabled=True)


@docs("inputs", "InputGroup")
def input_group(s):
    yield page(
        "InputGroup",
        "A field with an icon, text, button or key inside the same border. Focus highlights the whole group.",
        demo(group_url, "Prefix", "`start` takes text or a node.", width=24),
        demo(group_search, "Icon and shortcut", width=24),
        demo(group_copy, "With button", "`end` takes `Button`, `Kbd`, `Icon` or `Spinner`.", width=24),
        demo(group_debounce, "Debounce", "Same as `Input`: waits 500 ms without typing.", width=24),
        demo(group_disabled, "Disabled", width=24),
        also=("Kbd",),
        props={
            "target": "A `Field` of the state.",
            "start": "Text, node or list of nodes at the start.",
            "end": "Text, node or list of nodes at the end.",
            "icon": "Lucide icon at the start.",
            "label": "Label above the field.",
            "placeholder": "Supporting text.",
            "description": "Hint below.",
            "error": "Error message.",
            "type": "Same as `Input`.",
            "on_submit": "Handler called on Enter.",
            "debounce": "Milliseconds to wait before sending the text.",
            "disabled": "Turns the field off.",
        },
    )


# ---------------------------------------------------------------- Checkbox


def check_basic(s):
    yield Checkbox(InputsState.terms, "I accept the terms of use")
    yield Button("Continue", disabled=not s.inputs.terms, on_click=InputsState.accept_terms)


def check_description(s):
    yield Checkbox(InputsState.updates, "Get news", description="One email a month, at most.")


def check_all(s):
    i = s.inputs
    marked = sum((i.option_a, i.option_b, i.option_c))
    with Column(gap=2, align="start"):
        yield Checkbox(marked == 3, "Check all", indeterminate=0 < marked < 3, on_change=InputsState.set_all)
        with Column(gap=2, pad=0, css={"padding-left": "1.5rem"}):
            yield Checkbox(InputsState.option_a, "Notifications")
            yield Checkbox(InputsState.option_b, "Reminders")
            yield Checkbox(InputsState.option_c, "Weekly digest")


def check_disabled(s):
    with Column(gap=2):
        yield Checkbox(False, "Unavailable", disabled=True)
        yield Checkbox(True, "Always on", disabled=True)


@docs("inputs", "Checkbox")
def checkbox(s):
    yield page(
        "Checkbox",
        "A native checkbox, with label, description and the mixed state.",
        demo(check_basic, "Default"),
        demo(check_description, "With description"),
        demo(check_all, "Mixed state", "`indeterminate` marks the parent when only some children are on."),
        demo(check_disabled, "Disabled"),
        props={
            "target": "A boolean field of the state.",
            "label": "The text next to the box.",
            "indeterminate": "Shows the dash of the mixed state.",
            "description": "Supporting text under the label.",
            "on_change": "Handler that receives the value; replaces the automatic write.",
            "disabled": "Turns the box off.",
        },
    )


# ---------------------------------------------------------------- RadioGroup


def radio_basic(s):
    yield RadioGroup(
        InputsState.plan,
        [("free", "Free"), ("pro", "Pro"), ("team", "Team")],
        label="Plan",
    )
    yield Text(f"Chosen plan: {s.inputs.plan}", muted=True, size="sm")


def radio_description(s):
    yield RadioGroup(
        InputsState.shipping,
        [("standard", "Standard (5 days)"), ("express", "Express (2 days)")],
        label="Delivery",
        description="The time counts from payment.",
    )


def radio_horizontal(s):
    yield RadioGroup(InputsState.radio_h, [("s", "S"), ("m", "M"), ("l", "L")], label="Size", orientation="horizontal")


def radio_options_desc(s):
    yield RadioGroup(
        InputsState.plan_desc,
        [
            ("free", "Free", "To try it out, with limits."),
            ("pro", "Pro", "For daily use."),
            ("team", "Team", "Several people, one account."),
        ],
        label="Plan",
    )


def radio_disabled(s):
    yield RadioGroup("a", [("a", "Option A"), ("b", "Option B")], disabled=True)


@docs("inputs", "RadioGroup")
def radio_group(s):
    yield page(
        "RadioGroup",
        "One option among a few, with the keyboard arrows.",
        demo(radio_basic, "Default"),
        demo(radio_description, "With description"),
        demo(radio_horizontal, "Horizontal", '`orientation="horizontal"` puts the options side by side.'),
        demo(radio_options_desc, "Description per option", "The third item of an option is the description."),
        demo(radio_disabled, "Disabled"),
        props={
            "target": "The field with the chosen value.",
            "options": "List of `(value, label)` or `(value, label, description)`.",
            "orientation": "`vertical` (default) or `horizontal`.",
            "label": "Group name.",
            "description": "Supporting text.",
            "on_change": "Handler that receives the value; replaces the automatic write.",
            "disabled": "Turns the group off.",
        },
    )


# ---------------------------------------------------------------- Switch


def switch_basic(s):
    yield Switch(InputsState.airplane, "Airplane mode")
    yield Text("No network." if s.inputs.airplane else "Connected.", muted=True, size="sm")


def switch_settings(s):
    with Column(gap=4):
        yield Switch(InputsState.updates, "Updates", description="Installs by itself, overnight with `cron`.")
        yield Switch(InputsState.marketing, "Offers", description="Promotions and news by email.")


def switch_icon_only(s):
    with Row(gap=3):
        yield Switch(InputsState.updates, aria_label="Updates")
        yield Switch(InputsState.marketing, aria_label="Offers")
        yield Text("Updates and offers, with no text next to them.", muted=True, size="sm")


def switch_disabled(s):
    with Column(gap=3):
        yield Switch(False, "Unavailable", disabled=True)
        yield Switch(True, "Required", disabled=True)


@docs("inputs", "Switch")
def switch(s):
    yield page(
        "Switch",
        "Turns on and off. With `description`, it becomes the settings row: text on the left, switch on the right.",
        demo(switch_basic, "Default"),
        demo(switch_settings, "Settings row", width=26),
        demo(switch_icon_only, "Switch only", "No visible text (narrow lists): `aria_label` gives the name."),
        demo(switch_disabled, "Disabled"),
        props={
            "target": "A boolean field of the state.",
            "label": "The text next to the switch.",
            "aria_label": "Name for the screen reader when there is no visible `label`.",
            "description": "Supporting text, with `code`, **bold**, *italic* and links; becomes the settings row.",
            "on_change": "Handler that receives the value; replaces the automatic write.",
            "disabled": "Turns the switch off.",
        },
    )


# ---------------------------------------------------------------- Select


def select_basic(s):
    yield Select(
        InputsState.country,
        [("us", "United States"), ("ca", "Canada"), ("gb", "United Kingdom"), ("au", "Australia")],
        label="Country",
        placeholder="Pick a country",
    )
    yield Text(f"Country: {s.inputs.country or 'none'}", muted=True, size="sm")


def select_dots(s):
    yield Select(
        InputsState.status,
        [
            ("ok", "Operational", "dot:success"),
            ("slow", "Slow", "dot:warning"),
            ("down", "Down", "dot:destructive"),
        ],
        label="Status",
    )


def select_groups(s):
    yield Select(InputsState.food, FOODS, label="Food", placeholder="Pick a dish")
    yield Text("Fig is disabled.", muted=True, size="sm")


def select_small(s):
    yield Select(InputsState.status, [("ok", "Operational"), ("slow", "Slow")], label="Status", size="sm")


def select_dynamic(s):
    cities = CITIES if s.inputs.all_cities else CITIES[:3]
    yield Select(InputsState.city_pick, cities, label="City", placeholder="Pick", max_height="8rem")
    yield Button(
        "Only 3 cities" if s.inputs.all_cities else "Show all",
        variant="outline",
        size="sm",
        on_click=InputsState.toggle_cities,
    )


def select_error(s):
    yield Select(None, [("a", "Option A")], label="Category", placeholder="Pick", error="Pick a category.")


def select_disabled(s):
    yield Select("us", [("us", "United States")], label="Country", disabled=True)


@docs("inputs", "Select")
def select(s):
    yield page(
        "Select",
        "A dropdown list with keyboard and screen reader support. The third item of an option is an "
        "icon or `dot:<tone>`.",
        demo(select_basic, "Default", width=20),
        demo(select_dots, "With status dot", width=20),
        demo(select_groups, "Groups and disabled option", '`("Group", [options])` and `{"disabled": True}`.', width=20),
        demo(select_small, "Small size", width=20),
        demo(
            select_dynamic,
            "Changing options",
            "The open list follows Python; `max_height` makes it scroll.",
            width=20,
        ),
        demo(select_error, "With error", width=20),
        demo(select_disabled, "Disabled", width=20),
        props={
            "target": "The field with the chosen value.",
            "options": 'List of `(value, label)`, with an icon as the third item and `{"disabled": True}` as the last; '
            '`("Group", [options])` groups.',
            "placeholder": "Text when nothing is chosen.",
            "label": "Label above.",
            "description": "Hint below.",
            "error": "Error message.",
            "size": '`"md"` (default) or `"sm"`.',
            "max_height": "Maximum height of the list (CSS, like `12rem`); beyond it, it scrolls.",
            "on_change": "Handler that receives the value; replaces the automatic write.",
            "disabled": "Turns the selector off.",
        },
    )


# ---------------------------------------------------------------- Slider


def slider_basic(s):
    yield Slider(InputsState.volume, label="Volume", description=f"{s.inputs.volume}%")


def slider_range(s):
    low, high = s.inputs.span
    yield Slider(InputsState.span, label="Range", description=f"From {low} to {high}")


def slider_step(s):
    yield Slider(
        InputsState.temperature, min=16, max=30, step=0.5, label="Temperature", description=f"{s.inputs.temperature} °C"
    )


def slider_bubble(s):
    yield Slider(InputsState.level, label="Level", show_value=True)
    yield Slider(InputsState.bubble_span, label="Range", show_value=True)


def slider_vertical(s):
    yield Slider(InputsState.vertical, label="Vertical", orientation="vertical", show_value=True)


def slider_disabled(s):
    yield Slider(30, label="Locked", disabled=True)


@docs("inputs", "Slider")
def slider(s):
    yield page(
        "Slider",
        "A native slider. A value or a range: with a `(low, high)` tuple two thumbs appear.",
        demo(slider_basic, "Default", width=22),
        demo(slider_range, "Range", width=22),
        demo(slider_step, "Fractional step", width=22),
        demo(slider_bubble, "Value over the thumb", "Drag or focus: the value shows in a bubble.", width=22),
        demo(slider_vertical, "Vertical", "The minimum is at the bottom.", width=22),
        demo(slider_disabled, "Disabled", width=22),
        props={
            "target": "The field with the number, or the range tuple.",
            "min": "Smallest value.",
            "max": "Largest value.",
            "step": "Step; an integer returns `int`.",
            "label": "Label above.",
            "description": "Supporting text.",
            "show_value": "Shows the value in a bubble over the thumb, while dragging or focused.",
            "orientation": "`horizontal` (default) or `vertical`.",
            "on_change": "Handler that receives the value on each move.",
            "disabled": "Turns the slider off.",
        },
    )


# ---------------------------------------------------------------- Fieldset


def fieldset_basic(s):
    with Fieldset(legend="Address", description="Where we deliver the order."):
        yield Input(s.inputs.street, label="Street", placeholder="12 Maple Street")
        with Row(gap=3):
            yield Input(s.inputs.city, label="City", placeholder="Springfield")
            yield Input(s.inputs.zip, label="ZIP", placeholder="62701")
    parts = (s.inputs.street.value, s.inputs.city.value, s.inputs.zip.value)
    yield Text(", ".join(p for p in parts if p) or "Empty address", muted=True, size="sm")


def fieldset_disabled(s):
    with Fieldset(legend="Billing", description="Turned off: the children inherit it.", disabled=True):
        yield Input("", label="Card", placeholder="0000 0000 0000 0000")
        yield Checkbox(False, "Save for later")


def fieldset_check(s):
    with Fieldset(legend="Preferences"):
        yield Checkbox(InputsState.updates, "Get news")
        yield Switch(InputsState.airplane, "Airplane mode")


@docs("inputs", "Fieldset")
def fieldset(s):
    yield page(
        "Fieldset",
        "A group of fields with a legend and description. It is a real `<fieldset>`: `disabled` "
        "turns the children off.",
        demo(fieldset_basic, "Default", width=30),
        demo(fieldset_disabled, "Disabled", width=30),
        demo(fieldset_check, "Other controls", "Any control works as a child."),
        props={
            "legend": "The group title.",
            "description": "Supporting text under the legend.",
            "disabled": "Turns off all the controls inside.",
        },
    )


# ---------------------------------------------------------------- Form


def form_signup(s):
    i = s.inputs
    if i.f_done:
        yield Text(f"Done, {i.f_name.value}. We sent the receipt to {i.f_email.value}.")
        yield Button("Sign up someone else", variant="outline", on_click=InputsState.reset_form)
        return
    with Form(on_submit=InputsState.submit_form):
        yield Input(i.f_name, label="Full name", placeholder="Mary Smith", error=i.f_name_error or None)
        yield Input(
            i.f_email, label="Email", type="email", placeholder="name@example.com", error=i.f_email_error or None
        )
        with Row(justify="end"):
            yield Button("Sign up", icon="user-plus", submit=True)


@docs("inputs", "Form")
def form(s):
    yield page(
        "Form",
        "A `<form>`: Enter in a field or `Button(submit=True)` sends `on_submit`, without reloading the page.",
        demo(
            form_signup,
            "Sign-up with validation",
            "The handler validates in Python and writes the errors to the state.",
            width=24,
        ),
        props={
            "on_submit": "Handler called on submit (Enter or a `submit` button).",
        },
    )
