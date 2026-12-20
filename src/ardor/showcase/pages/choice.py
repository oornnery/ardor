"""Choice: Combobox, Tags, Calendar, DatePicker, ColorPicker, InputOTP, Rating and SortableList."""

from __future__ import annotations

from datetime import date

from ardor import (
    Badge,
    Button,
    Calendar,
    ColorPicker,
    Column,
    Combobox,
    DatePicker,
    InputOTP,
    Rating,
    Row,
    SortableList,
    State,
    Tags,
    Text,
    toast,
)

from ..kit import demo, page
from ..registry import docs

FRAMEWORKS = [
    ("fastapi", "FastAPI", "zap"),
    ("django", "Django"),
    ("flask", "Flask"),
    ("litestar", "Litestar"),
    ("starlette", "Starlette"),
]
STACK = [("python", "Python"), ("rust", "Rust"), ("go", "Go"), ("typescript", "TypeScript"), ("sql", "SQL")]
STATUS = [("open", "Open", "dot:success"), ("review", "In review", "dot:warning"), ("closed", "Closed", "dot:info")]
CODECS = [("opus", "Opus"), ("g722", "G.722"), ("pcmu", "PCMU"), ("pcma", "PCMA"), ("ilbc", "iLBC")]
SWATCHES = ("#ef4444", "#f59e0b", "#22c55e", "#3b82f6", "#8b5cf6")
LANGS = [
    ("Compiled", [("rust", "Rust"), ("go", "Go"), ("cpp", "C++", {"disabled": True})]),
    ("Interpreted", [("python", "Python"), ("ruby", "Ruby")]),
]
OTP_CODE = "482913"


def dmy(iso: str) -> str:
    """`2026-12-22` → `22/12/2026`."""
    return date.fromisoformat(iso).strftime("%d/%m/%Y") if iso else "none"


class ChoiceState(State):
    framework: str | None = "fastapi"
    stack: tuple[str, ...] = ("python", "sql")
    topics: tuple[str, ...] = ("python",)
    lang: str | None = None
    searching: bool = False
    more_langs: bool = False
    status: str | None = "review"
    tags: tuple[str, ...] = ("python", "ui")
    recipients: tuple[str, ...] = ()
    day: str = "2026-12-22"
    window_day: str = "2026-12-15"
    deadline: str = ""
    trip: str = "2027-01-10"
    holiday: tuple[str, str] = ("2026-12-21", "2026-12-26")
    stay: tuple[str, str] = ("", "")
    monday_day: str = "2026-12-22"
    color: str = "#6366f1"
    brand: str = "#22c55e"
    otp: str = ""
    otp_state: str = "idle"
    pin: str = ""
    stars: int = 3
    nps: int = 8
    codecs: tuple[str, ...] = ("opus", "pcmu")

    def toggle_searching(self) -> None:
        self.searching = not self.searching

    def toggle_langs(self) -> None:
        self.more_langs = not self.more_langs
        if not self.more_langs and self.lang == "ruby":
            self.lang = None

    def check_code(self, code: str) -> None:
        ok = code == OTP_CODE
        self.otp_state = "ok" if ok else "wrong"
        toast("Code confirmed" if ok else "Wrong code", tone="success" if ok else "destructive")

    def clear_code(self) -> None:
        self.otp, self.otp_state = "", "idle"

    def type_otp(self, code: str) -> None:
        self.otp = code
        if self.otp_state != "idle":
            self.otp_state = "idle"

    def pick_swatch(self, color: str) -> None:
        self.brand = color


# ---------------------------------------------------------------- Combobox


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
        demo(combobox_create, "Create what does not exist", '`allow_create=True` offers "Create «text»".', width=22),
        demo(combobox_loading, "Loading", "`loading=True` puts a spinner in the list.", width=22),
        demo(combobox_disabled, "Disabled", width=22),
        props={
            "target": "The field with the choice (or the tuple, with `multi`).",
            "options": "List of `(value, label)`, with an optional Lucide icon or `dot:<tone>`; "
            '`{"disabled": True}` in the last item and `("Group", [options])`, as in `Select`.',
            "multi": "Allows several choices; the value becomes a tuple.",
            "allow_create": 'With no match, offers "Create «text»" and returns the new text (up to 100 characters).',
            "loading": "Shows a spinner in the list.",
            "placeholder": "Text when nothing is chosen.",
            "label": "Label above the field.",
            "description": "Hint below.",
            "error": "Error message.",
            "on_change": "Handler that receives the choice; replaces the automatic write.",
            "disabled": "Turns the field off.",
        },
    )


# ---------------------------------------------------------------- Tags


def tags_basic(s):
    yield Tags(ChoiceState.tags, label="Tags", placeholder="Type and press Enter")
    yield Text(f"{len(s.choice.tags)} tags: {', '.join(s.choice.tags) or 'none'}", muted=True, size="sm")


def tags_description(s):
    yield Tags(
        ChoiceState.recipients,
        label="Recipients",
        placeholder="name@example.com",
        description="Backspace on an empty field removes the last one.",
    )


def tags_disabled(s):
    yield Tags(("launch", "urgent"), label="Labels", disabled=True)


@docs("choice", "Tags")
def tags(s):
    yield page(
        "Tags",
        "Editable tags: Enter adds, the × (or Backspace on an empty field) removes.",
        demo(tags_basic, "Default", "The value is a tuple of texts, with no duplicates.", width=22),
        demo(tags_description, "With a description", width=22),
        demo(tags_disabled, "Disabled", width=22),
        props={
            "target": "A field with the tuple of tags.",
            "label": "Label above the field.",
            "placeholder": "Hint text when the field is empty.",
            "description": "Hint below.",
            "error": "Error message.",
            "on_change": "Handler that receives the tuple; replaces the automatic write.",
            "disabled": "Turns the field off.",
        },
    )


# ---------------------------------------------------------------- Calendar


def calendar_basic(s):
    yield Calendar(ChoiceState.day)
    yield Text(f"Date: {dmy(s.choice.day)}", muted=True, size="sm")


def calendar_range(s):
    yield Calendar(ChoiceState.window_day, min="2026-12-10", max="2026-12-28")
    yield Text("Only December 10 to 28.", muted=True, size="sm")


def calendar_period(s):
    yield Calendar(ChoiceState.holiday, mode="range")
    start, end = s.choice.holiday
    yield Text(f"From {dmy(start)} to {dmy(end)}", muted=True, size="sm")


def calendar_monday(s):
    yield Calendar(ChoiceState.monday_day, first_day=1)


def calendar_disabled(s):
    yield Calendar("2026-12-24", disabled=True)


@docs("choice", "Calendar")
def calendar(s):
    yield page(
        "Calendar",
        "A month calendar. The value is an ISO date (`YYYY-MM-DD`); the arrows move across days; "
        "month and year are in the header.",
        demo(calendar_basic, "Default", "PageUp and PageDown change the month; the change runs only in the browser."),
        demo(calendar_range, "With limits", "`min` and `max` turn off the days outside."),
        demo(
            calendar_period,
            "Range",
            "The first click marks the start, the second the end.",
        ),
        demo(calendar_monday, "Week starting on Monday", "`first_day=1`."),
        demo(calendar_disabled, "Disabled"),
        props={
            "target": 'A field with the ISO date; with `mode="range"`, the tuple `(start, end)`.',
            "min": "First accepted date.",
            "max": "Last accepted date.",
            "mode": '`"single"` (default) or `"range"`.',
            "first_day": "First day of the week: 0 Sunday (default), 1 Monday.",
            "on_change": "Handler that receives the date; replaces the automatic write.",
            "disabled": "Turns the calendar off.",
        },
    )


# ---------------------------------------------------------------- DatePicker


def datepicker_basic(s):
    yield DatePicker(ChoiceState.deadline, label="Delivery deadline", placeholder="Pick a date")
    yield Text(f"Deadline: {dmy(s.choice.deadline)}", muted=True, size="sm")


def datepicker_limits(s):
    yield DatePicker(
        ChoiceState.trip,
        label="Trip date",
        min="2026-12-19",
        max="2027-06-30",
        description="Only from today to June 2027.",
    )


def datepicker_range(s):
    yield DatePicker(ChoiceState.stay, label="Stay", mode="range", first_day=1)
    start, end = s.choice.stay
    yield Text(f"From {dmy(start)} to {dmy(end)}", muted=True, size="sm")


def datepicker_error(s):
    late = bool(s.choice.deadline) and s.choice.deadline < "2026-12-19"
    yield DatePicker(ChoiceState.deadline, label="Deadline", error="The deadline has passed." if late else None)


def datepicker_disabled(s):
    yield DatePicker("2026-12-25", label="Christmas", disabled=True)


@docs("choice", "DatePicker")
def date_picker(s):
    yield page(
        "DatePicker",
        "A field to type `dd/mm/yyyy` and a button that opens the `Calendar` in a popover.",
        demo(datepicker_basic, "Default", "Type the date or pick it on the calendar.", width=20),
        demo(datepicker_limits, "With limits", width=20),
        demo(datepicker_range, "Range", "Type `dd/mm/yyyy - dd/mm/yyyy` or click start and end.", width=22),
        demo(datepicker_error, "With an error", "The error comes from the view; here, a date before today.", width=20),
        demo(datepicker_disabled, "Disabled", width=20),
        props={
            "target": 'A field with the ISO date; with `mode="range"`, the tuple `(start, end)`.',
            "min": "First accepted date.",
            "max": "Last accepted date.",
            "mode": '`"single"` (default) or `"range"`.',
            "first_day": "First day of the week: 0 Sunday (default), 1 Monday.",
            "label": "Label above the field.",
            "description": "Hint below.",
            "error": "Error message.",
            "placeholder": "Text of the field with no date.",
            "on_change": "Handler that receives the date; replaces the automatic write.",
            "disabled": "Turns the picker off.",
        },
    )


# ---------------------------------------------------------------- ColorPicker


def color_basic(s):
    yield ColorPicker(ChoiceState.color, label="Theme color")
    yield Text(f"Color: {s.choice.color}", muted=True, size="sm")


def color_swatches(s):
    with Row(gap=2, align="center"):
        for swatch in SWATCHES:
            yield Button(
                icon="check" if s.choice.brand == swatch else None,
                size="sm",
                on_click=ChoiceState.pick_swatch,
                value=swatch,
                css={"background": swatch, "color": "white", "border-color": swatch},
                tooltip=swatch,
                key=f"swatch-{swatch}",
            )
    yield ColorPicker(ChoiceState.brand, label="Or pick another", description=f"Brand: {s.choice.brand}")


def color_disabled(s):
    yield ColorPicker("#f59e0b", label="Fixed color", disabled=True)


@docs("choice", "ColorPicker")
def color_picker(s):
    yield page(
        "ColorPicker",
        "A `#rrggbb` color: a swatch that opens the system picker and a field to type the hex.",
        demo(color_basic, "Default", "Accepts `#rgb` and `#rrggbb`; the value is always lowercase `#rrggbb`."),
        demo(color_swatches, "With swatches", "Fixed buttons and the picker write to the same field.", width=20),
        demo(color_disabled, "Disabled"),
        props={
            "target": "A text field with the `#rrggbb` color.",
            "label": "Label above the picker.",
            "description": "Hint below.",
            "error": "Error message.",
            "on_change": "Handler that receives the color; replaces the automatic write.",
            "disabled": "Turns the picker off.",
        },
    )


# ---------------------------------------------------------------- InputOTP


def otp_basic(s):
    yield InputOTP(
        s.choice.otp,
        length=6,
        label="Verification code",
        description="Try 482913.",
        error="Wrong code." if s.choice.otp_state == "wrong" else None,
        on_change=ChoiceState.type_otp,
        on_complete=ChoiceState.check_code,
    )
    if s.choice.otp_state == "ok":
        yield Badge("Verified", tone="success", dot=True)


def otp_pin(s):
    yield InputOTP(ChoiceState.pin, length=4, label="4-digit PIN")
    yield Text(f"Typed: {len(s.choice.pin)} of 4", muted=True, size="sm")


def otp_disabled(s):
    yield InputOTP("123", length=6, label="Code sent", disabled=True)


@docs("choice", "InputOTP")
def input_otp(s):
    yield page(
        "InputOTP",
        "A code of `length` digits, one box per digit; accepts pasting the whole code.",
        demo(otp_basic, "Default", "`on_complete` runs when the last digit goes in.", width=22),
        demo(otp_pin, "Four digits", width=22),
        demo(otp_disabled, "Disabled", width=22),
        props={
            "target": "A text field with the digits.",
            "length": "How many digits.",
            "label": "Label above the boxes.",
            "description": "Hint below.",
            "error": "Error message.",
            "on_change": "Handler that receives the partial text on each edit.",
            "on_complete": "Handler called with the whole code.",
            "disabled": "Turns the field off.",
        },
    )


# ---------------------------------------------------------------- Rating


def rating_basic(s):
    yield Rating(ChoiceState.stars, label="Rating")
    yield Text(f"{s.choice.stars} of 5 stars", muted=True, size="sm")


def rating_max(s):
    yield Rating(ChoiceState.nps, max=10, label="From 0 to 10, how likely are you to recommend the product?")


def rating_disabled(s):
    yield Rating(4, label="Average score", disabled=True)


@docs("choice", "Rating")
def rating(s):
    yield page(
        "Rating",
        "Stars from 0 to `max`. Clicking the marked star resets the score.",
        demo(rating_basic, "Default"),
        demo(rating_max, "Larger scale", "`max=10` draws ten stars."),
        demo(rating_disabled, "Read only"),
        props={
            "target": "An integer field with the score.",
            "max": "How many stars.",
            "label": "Control name for screen readers.",
            "on_change": "Handler that receives the score; replaces the automatic write.",
            "disabled": "Turns the control off.",
        },
    )


# ---------------------------------------------------------------- SortableList


def sortable_basic(s):
    yield SortableList(ChoiceState.codecs, CODECS, label="Codecs, from preferred to last")
    names = dict(CODECS)
    yield Text(" > ".join(names[c] for c in s.choice.codecs) or "none", muted=True, size="sm")


def sortable_description(s):
    with Column(gap=2):
        yield SortableList(
            ChoiceState.codecs,
            CODECS,
            label="Order of attempts",
            description="Drag by the handle or use ↑ and ↓. The × removes; the + puts it back.",
        )


def sortable_disabled(s):
    yield SortableList(("opus", "g722"), CODECS, label="Fixed order", disabled=True)


@docs("choice", "SortableList")
def sortable_list(s):
    yield page(
        "SortableList",
        "A list reordered by dragging. The value is the tuple of the chosen ones, in order.",
        demo(sortable_basic, "Default", "Options left out become chips with +.", width=24),
        demo(sortable_description, "With a description", "Shares the field with the demo above.", width=24),
        demo(sortable_disabled, "Disabled", width=24),
        props={
            "target": "A field with the tuple of the chosen ones, in order.",
            "options": "List of `(value, label)`.",
            "label": "Label above the list.",
            "description": "Hint below.",
            "on_change": "Handler that receives the tuple; replaces the automatic write.",
            "disabled": "Turns the list off.",
        },
    )
