"""Content, part 1: Text, Heading, Card, Stat, Badge, Icon, Avatar, Image, Kbd and Code."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta

from ardor import (
    Avatar,
    AvatarGroup,
    Badge,
    Button,
    Card,
    CardAction,
    CardFooter,
    Code,
    Column,
    Field,
    Grid,
    Heading,
    Icon,
    Image,
    Input,
    Kbd,
    Row,
    Slider,
    Stat,
    State,
    Text,
    ToggleGroup,
    toast,
)

from ..kit import demo, page
from ..registry import docs
from ._media import AVATAR, AVATAR_GREEN, AVATAR_WARM, PHOTO, PHOTO_GREEN, PHOTO_WARM

SAMPLE_MARKDOWN = """## Release notes

This release brings new **themes** and *shortcuts*. See the full `CHANGELOG`.

- Cards with a corner action
- Table with filter and pagination

> Update with `uv add ardor`.
"""


class ContentState(State):
    progress: int = 30
    running: bool = False
    step: int = 1
    step_v: int = 1
    step_error: bool = False
    banner_open: bool = True
    alert_open: bool = True
    loaded: bool = False
    loading: bool = False
    md: Field = Field(SAMPLE_MARKDOWN)
    item_pick: str = ""
    saved_at: datetime = datetime.now() - timedelta(minutes=3)
    plan: str = "Pro"
    notified: bool = False
    has_project: bool = False
    project: Field = Field()
    period: str = "month"
    icon_size: int = 24
    group_max: int = 4

    def notify(self) -> None:
        self.notified = True
        toast("Invite sent", description="ann@example.com", tone="success")

    def add_project(self) -> None:
        self.has_project = True

    def remove_project(self) -> None:
        self.has_project = False

    def clear_project(self) -> None:
        self.project = Field()

    def create_project(self) -> None:
        toast("Project created", tone="success", description=self.project.value or "no name")
        self.project = Field()

    def undo_notify(self) -> None:
        self.notified = False

    async def run_progress(self) -> None:
        self.running, self.progress = True, 0
        while self.progress < 100:
            await asyncio.sleep(0.15)
            self.progress = min(100, self.progress + 10)
        self.running = False
        toast("Upload complete", tone="success")

    def bump(self, delta: int) -> None:
        self.progress = max(0, min(100, self.progress + delta))

    def less(self) -> None:
        self.bump(-10)

    def more(self) -> None:
        self.bump(10)

    def toggle_step_error(self) -> None:
        self.step_error = not self.step_error

    def next_step(self) -> None:
        self.step = min(self.step + 1, 3)

    def prev_step(self) -> None:
        self.step = max(self.step - 1, 0)

    def close_banner(self) -> None:
        self.banner_open = False

    def reopen_banner(self) -> None:
        self.banner_open = True

    def close_alert(self) -> None:
        self.alert_open = False

    def reopen_alert(self) -> None:
        self.alert_open = True

    async def load(self) -> None:
        self.loading, self.loaded = True, False
        await asyncio.sleep(1.5)
        self.loading, self.loaded = False, True

    def reset_load(self) -> None:
        self.loaded = False

    def pick_item(self, name: str) -> None:
        self.item_pick = name

    def save(self) -> None:
        self.saved_at = datetime.now()
        toast("Saved just now")


# ---------------------------------------------------------------- Text


def text_basic():
    with Column(gap=1):
        yield Text("Text at the default size.")
        yield Text("Muted text, for support.", muted=True)
        yield Text("Highlighted text.", weight="semibold")


def text_sizes():
    with Column(gap=1, align="center"):
        for size in ("xs", "sm", "base", "lg", "xl", "2xl"):
            yield Text(f"Size {size}", size=None if size == "base" else size)


def text_mono_truncate():
    with Column(gap=2, width=80):
        yield Text("a3f9c2e1-7b44-4d10-9a2e-0c5e8d1f6b73", mono=True, size="sm")
        yield Text("Quarterly sales report for the southern region, final reviewed version", truncate=True)


@docs("content", "Text")
def text_page(s):
    yield page(
        "Text",
        "Plain text. A `str` yielded by the view already becomes a `Text`; the component sets size, weight and color.",
        demo(text_basic, "Default", "`muted` fades the color and `weight` thickens the letters."),
        demo(text_sizes, "Sizes", "From `xs` to `4xl`; without `size` it is the base size."),
        demo(
            text_mono_truncate,
            "Code and truncation",
            "`mono` suits IDs; `truncate` cuts with an ellipsis and hover shows the whole text.",
        ),
        props={
            "text": "The content; any value becomes text.",
            "size": "`xs`, `sm`, `lg`, `xl`, `2xl`, `3xl` or `4xl`; with no value, the base size.",
            "weight": "`medium`, `semibold` or `bold`.",
            "muted": "Faded color, for supporting text.",
            "mono": "Monospaced font.",
            "truncate": "Cuts what overflows the width, with an ellipsis; while cut, the whole text is the hover hint.",
        },
    )


# ---------------------------------------------------------------- Heading


def heading_levels():
    with Column(gap=2):
        yield Heading("Heading level 1", level=1)
        yield Heading("Heading level 2", level=2)
        yield Heading("Heading level 3", level=3)
        yield Heading("Heading level 4", level=4)


def heading_section():
    with Column(gap=1):
        yield Heading("Billing", level=2)
        yield Text("Revenue and expenses for the last 12 months.", muted=True)


@docs("content", "Heading")
def heading_page(s):
    yield page(
        "Heading",
        "A section heading, from `<h1>` to `<h4>`. The level sets the size and the place in the page structure.",
        demo(heading_levels, "Levels", "Use one `level=1` per page and go down without skipping levels."),
        demo(heading_section, "With support text", "A muted `Text` below explains the section."),
        props={
            "text": "The heading text.",
            "level": "From 1 (largest) to 4 (smallest).",
        },
    )


# ---------------------------------------------------------------- Card


def card_basic(s):
    with Card(title="Create project", description="Start from a ready-made template.", width="100%"):
        yield Input(s.content.project, label="Name", placeholder="my-project")
        yield CardFooter(
            Button("Clear", variant="outline", on_click=ContentState.clear_project),
            Button("Create", variant="primary", on_click=ContentState.create_project),
        )


def card_action(s):
    with Card(title="Notifications", description="You have 3 unread messages.", width="100%"):
        yield CardAction(Button(icon="settings", variant="ghost", size="sm", tooltip="Settings"))
        for who, what in (("Ann", "commented on your request"), ("Ben", "sent a file"), ("Cara", "mentioned you")):
            yield Text(f"{who} {what}", size="sm")


def card_icon():
    with Grid(cols=2, gap=3, width="100%"):
        yield Card(Text("All 21 steps passed.", muted=True), title="Tests", icon="circle-check", meta="21 of 21")
        yield Card(Text("2 open vulnerabilities.", muted=True), title="Security", icon="shield-alert", meta="2 alerts")


def card_plain():
    with Card(width="100%"):
        yield Heading("$1,299.90", level=2)
        yield Text("Order total, with free shipping.", muted=True, size="sm")


@docs("content", "Card")
def card_page(s):
    yield page(
        "Card",
        "A card to group content: title, description, body, corner action and footer.",
        demo(card_basic, "With a footer", "`CardFooter` puts the actions aligned to the right.", width=24),
        demo(card_action, "Corner action", "`CardAction` sits beside the title.", width=26),
        demo(card_icon, "Icon and meta", "`icon` goes before the title and `meta` after, muted.", width=36),
        demo(card_plain, "Without a header", "Without `title` the card is just the box.", width=22),
        props={
            "title": "The card title.",
            "description": "A supporting line below the title.",
            "icon": "Lucide icon before the title.",
            "meta": 'Muted text after the title (`"21 of 21"`).',
        },
        also=("CardAction", "CardFooter"),
    )


# ---------------------------------------------------------------- Stat


def stat_basic(s):
    year = s.content.period == "year"
    yield ToggleGroup(ContentState.period, [("month", "Month"), ("year", "Year")], required=True)
    with Row(gap=8, align="start"):
        yield Stat("Revenue", "$561k" if year else "$48.2k", delta="+12%", tone="success")
        yield Stat("Cancellations", "412" if year else "37", delta="+5%", tone="destructive")
        yield Stat("Customers", "1,284")


def stat_small():
    with Row(gap=3):
        yield Stat("Online", "128", size="sm", dot="success")
        yield Stat("On hold", "14", size="sm", dot="warning")
        yield Stat("Offline", "2", size="sm", dot="destructive")


@docs("content", "Stat")
def stat_page(s):
    yield page(
        "Stat",
        "A highlighted number with a label and a change. The piece of any metrics panel.",
        demo(stat_basic, "With a change", "`delta` shows the change and `tone` paints it green or red."),
        demo(stat_small, "Compact", '`size="sm"` becomes the small panel box; `dot` adds a status dot.'),
        props={
            "label": "What the number measures.",
            "value": "The highlighted number.",
            "delta": 'The change (`"+4%"`), below the number.',
            "tone": "The color of the change: `success`, `destructive`...",
            "size": "`default` or `sm` (small box).",
            "dot": "A status dot before the value, with the given tone.",
        },
    )


# ---------------------------------------------------------------- Badge


def badge_tones():
    with Row(wrap=True, gap=2, justify="center"):
        yield Badge("Default")
        yield Badge("Secondary", tone="secondary")
        yield Badge("Outline", tone="outline")
        yield Badge("Success", tone="success")
        yield Badge("Warning", tone="warning")
        yield Badge("Error", tone="destructive")
        yield Badge("Info", tone="info")


def badge_dot():
    with Row(wrap=True, gap=2, justify="center"):
        yield Badge("Recording", tone="outline", dot="destructive")
        yield Badge("Online", tone="outline", dot="success")
        yield Badge("In review", tone="warning", dot=True)


def badge_context():
    with Row(gap=2):
        yield Text("Order #1042", weight="medium")
        yield Badge("Paid", tone="success")
        yield Badge("3 items", tone="secondary")


@docs("content", "Badge")
def badge_page(s):
    yield page(
        "Badge",
        "A short label for status, count or category.",
        demo(badge_tones, "Tones", "`tone` picks the color by meaning: success, warning, error."),
        demo(badge_dot, "With a dot", '`dot=True` uses the text color; `dot="success"` picks the color.'),
        demo(badge_context, "In text", "Fits beside a heading or in a list row."),
        props={
            "text": "The badge text.",
            "tone": "`default`, `secondary`, `outline`, `success`, `warning`, `destructive` or `info`.",
            "dot": "A dot before the text: `True` or the dot tone.",
        },
    )


# ---------------------------------------------------------------- Icon


def icon_sizes(s):
    yield Icon("heart", size=s.content.icon_size)
    yield Slider(ContentState.icon_size, min=12, max=64, label=f"Size: {s.content.icon_size}px")


def icon_gallery():
    names = (
        "house",
        "user",
        "settings",
        "bell",
        "search",
        "mail",
        "calendar",
        "star",
        "trash-2",
        "download",
        "lock",
        "globe",
    )
    with Grid(cols=6, gap=4):
        for name in names:
            with Column(gap=1, align="center"):
                yield Icon(name, size=20)
                yield Text(name, size="xs", muted=True)


def icon_color():
    with Row(gap=3):
        yield Icon("circle-check", size=22, css={"color": "var(--success, #16a34a)"})
        yield Icon("triangle-alert", size=22, css={"color": "#d97706"})
        yield Icon("circle-x", size=22, css={"color": "var(--destructive)"})
        yield Icon("info", size=22, css={"color": "var(--muted-foreground)"})


@docs("content", "Icon")
def icon_page(s):
    yield page(
        "Icon",
        "A Lucide icon by name. A name that does not exist raises an error with similar suggestions.",
        demo(icon_sizes, "Sizes", "`size` is in pixels (default 16).", width=18),
        demo(icon_gallery, "A few names", "There are over a thousand; see them all at lucide.dev.", width=34),
        demo(icon_color, "Color", 'The icon inherits the text color; change it with `css={"color": ...}`.'),
        props={
            "name": 'The Lucide icon name (`"server"`, `"layout-dashboard"`).',
            "size": "Side of the icon, in pixels.",
        },
    )


# ---------------------------------------------------------------- Avatar


def avatar_basic():
    with Row(gap=3):
        yield Avatar(name="Ann Smith")
        yield Avatar(name="Ben")
        yield Avatar(name="Cara Dunn Lee")
        yield Avatar()


def avatar_photo():
    with Row(gap=3):
        yield Avatar(src=AVATAR, name="Ann Smith")
        yield Avatar(src=AVATAR_WARM, name="Ben Lee")
        yield Avatar(src=AVATAR_GREEN, name="Cara Dunn")


def avatar_group(s):
    team = (
        Avatar(src=AVATAR, name="Ann Smith"),
        Avatar(src=AVATAR_WARM, name="Ben Lee"),
        Avatar(src=AVATAR_GREEN, name="Cara Dunn"),
        Avatar(name="Dave Rock"),
        Avatar(name="Eve Lin"),
        Avatar(name="Cal Moore"),
    )
    with Column(gap=3):
        yield Slider(ContentState.group_max, min=1, max=6, label=f"max: {s.content.group_max}")
        yield AvatarGroup(*team, max=s.content.group_max)
        yield AvatarGroup(*team[:3], size="lg")


def avatar_broken():
    with Row(gap=3):
        yield Avatar(src="/missing.png", name="Ann Smith")


def avatar_sizes():
    with Row(gap=3, align="center"):
        yield Avatar(name="Ann Smith", size="sm")
        yield Avatar(name="Ann Smith")
        yield Avatar(name="Ann Smith", size="lg")
        yield Avatar(name="Ann Smith", size=16)
        yield Avatar(src=AVATAR, name="Ann Smith", size=20)


@docs("content", "Avatar")
def avatar_page(s):
    yield page(
        "Avatar",
        "A person's photo, or the initials of the name when there is no photo.",
        demo(avatar_basic, "Initials", "The initials come from `name`: first and last word; with no name, `?`."),
        demo(avatar_photo, "With a photo", "`src` accepts a path, URL or `data:`."),
        demo(
            avatar_group,
            "In a group",
            "`AvatarGroup` overlaps the avatars; what goes past `max` becomes `+N`, with the names in a hint.",
        ),
        demo(avatar_broken, "A photo that fails", "If the image does not load, the initials show."),
        demo(
            avatar_sizes,
            "Sizes",
            "`size`: `sm`, `md` (default), `lg` or a scale number (16 = 4rem). Initials and photo follow.",
        ),
        props={
            "src": "The photo: path, URL or `data:`.",
            "trusted": "True: accepts `src` on localhost or an internal network (your own address, not external data).",
            "name": "The name; becomes the initials when there is no `src`.",
            "size": "`sm`, `md` (default), `lg` or a scale number (4 = 1rem).",
            "AvatarGroup(max=)": "How many avatars show (4); the rest becomes `+N` with a hint of the names.",
            "AvatarGroup(size=)": "The size of all avatars in the group, as in `Avatar`.",
        },
    )


# ---------------------------------------------------------------- Image


def image_basic():
    yield Image(PHOTO, alt="Mountains at dusk", width=96, height=48)


def image_fit():
    with Row(gap=3, align="start"):
        for fit in ("cover", "contain", "fill"):
            with Column(gap=1, align="center"):
                yield Image(
                    PHOTO_WARM,
                    alt=f"Dune, fit {fit}",
                    fit=fit,
                    width=36,
                    height=36,
                    css={"border": "1px solid var(--border)"},
                )
                yield Text(fit, mono=True, size="xs", muted=True)


def image_rounded():
    with Row(gap=3):
        yield Image(PHOTO_GREEN, alt="Green valley", width=28, height=28, css={"border-radius": "9999px"})
        yield Image(PHOTO, alt="Mountains", width=44, height=28, css={"border-radius": "0.75rem"})


@docs("content", "Image")
def image_page(s):
    yield page(
        "Image",
        "A local, remote or `data:` image, with `alt` for screen readers and `fit` for the crop.",
        demo(image_basic, "Default", "Give `width` and `height`; without them the image takes its source size."),
        demo(
            image_fit,
            "Fit",
            "`fit` is `object-fit`: `cover` crops, `contain` shows it whole, `fill` stretches.",
            width=30,
        ),
        demo(image_rounded, "Corners", 'Round them with `css={"border-radius": ...}`.'),
        props={
            "src": "Path, URL or `data:`.",
            "trusted": "True: accepts `src` on localhost or an internal network (your own address, not external data).",
            "alt": "Alternative text, read by screen readers.",
            "fit": "`cover`, `contain`, `fill`, `none` or `scale-down`.",
        },
    )


# ---------------------------------------------------------------- Kbd


def kbd_basic():
    with Row(gap=2):
        yield Kbd("Esc")
        yield Kbd("Enter")
        yield Kbd("Tab")


def kbd_combo():
    with Row(gap=4):
        yield Kbd("Ctrl+K")
        yield Kbd("Ctrl+Shift+P")
        yield Kbd("Alt+←")


def kbd_inline():
    with Row(gap=2):
        yield Text("To search, press")
        yield Kbd("Ctrl+K")
        yield Text("on any screen.")


@docs("content", "Kbd")
def kbd_page(s):
    yield page(
        "Kbd",
        "A key or keyboard shortcut, styled like a real key.",
        demo(kbd_basic, "Keys"),
        demo(kbd_combo, "Shortcuts", "Write the combination as one text."),
        demo(kbd_inline, "Mid-sentence"),
        props={"text": 'The key or combination (`"Ctrl+K"`).'},
    )


# ---------------------------------------------------------------- Code


def code_python():
    yield Code(
        "from ardor import App, Button\n\n\ndef view():\n    yield Button('Hi')\n\n\nApp(None, view).run()",
        lang="python",
    )


def code_json():
    yield Code('{\n  "name": "ardor",\n  "version": "0.0.13",\n  "active": true\n}', lang="json")


def code_shell():
    yield Code("uv add ardor\nuv run python app.py", lang="bash")


def code_plain():
    yield Code("No language: just the block, no colors.")


def code_tokens():
    yield Code(
        tokens=[
            ("-- query", "comment"),
            ("\n", "name"),
            ("SELECT", "keyword"),
            (" ", "name"),
            ("count", "function"),
            ("(", "punctuation"),
            ("*", "name"),
            (")", "punctuation"),
            (" ", "name"),
            ("FROM", "keyword"),
            (" users ", "name"),
            ("WHERE", "keyword"),
            (" age > ", "name"),
            ("18", "number"),
            (" ", "name"),
            ("AND", "keyword"),
            (" name = ", "name"),
            ("'<b>Ana</b>'", "string"),
        ],
        lang="sql",
    )


@docs("content", "Code")
def code_doc(s):
    yield page(
        "Code",
        "A code block with syntax highlighting and a copy button.",
        demo(code_python, "Python", width=34),
        demo(code_json, "JSON", width=34),
        demo(code_shell, "Terminal", width=34),
        demo(code_plain, "No language", width=34),
        demo(
            code_tokens,
            "Python tokens",
            "For a language the lib does not know: each piece comes with its class; the text is always escaped.",
            width=34,
        ),
        props={
            "text": "The code.",
            "lang": "`python`, `js`, `json` or `bash` turns on highlighting; with no value, plain text.",
            "tokens": (
                "List of `(text, class)`, instead of `text`. Classes: `name` (no color), `keyword`, `string`, "
                "`number`, `comment`, `function`, `builtin`, `decorator`, `tag`, `attribute`, `punctuation`; "
                "any other raises `ValueError`."
            ),
        },
    )
