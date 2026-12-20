"""Content, part 2: Markdown, Empty, Skeleton, Alert, Banner, Progress, Spinner, Timeline, Stepper, Item,
DescriptionList and RelativeTime."""

from __future__ import annotations

from datetime import datetime, timedelta

from ardor import (
    Alert,
    Avatar,
    Banner,
    Button,
    Card,
    Column,
    DescriptionList,
    Empty,
    Grid,
    Item,
    ItemGroup,
    Markdown,
    Progress,
    RelativeTime,
    Row,
    Separator,
    Skeleton,
    Spinner,
    Stepper,
    Text,
    TextArea,
    Timeline,
)

from ..kit import demo, page
from ..registry import docs
from ._media import AVATAR, AVATAR_GREEN, AVATAR_WARM
from .content import ContentState

# ---------------------------------------------------------------- Markdown


def markdown_basic():
    yield Markdown(
        "## Getting started\n\nInstall with `uv add ardor` and open your **first window** in a few lines.\n\n"
        "- Write the view in Python\n- Run with `uv run`\n\nSee also the [guide](https://example.com)."
    )


def markdown_code():
    yield Markdown(
        "A view is a function that yields components:\n\n"
        "```python\ndef view(s):\n    yield Text('Hello')\n```\n\n> No HTML or JavaScript.",
    )


def markdown_live(s):
    with Grid(cols=2, gap=4, align="start", width="100%"):
        yield TextArea(s.content.md, label="Markdown", rows=9)
        yield Markdown(s.content.md.value)


@docs("content", "Markdown")
def markdown_page(s):
    yield page(
        "Markdown",
        "Markdown text: headings, lists, code, quotes and links. What is not Markdown becomes escaped text.",
        demo(markdown_live, "Default", "Edit on the left; the preview follows every keystroke.", width=48),
        demo(markdown_basic, "Plain text", width=34),
        demo(markdown_code, "With code and a quote", width=34),
        props={"text": "The Markdown. Links only accept `http`, `https` and `mailto`."},
    )


# ---------------------------------------------------------------- Empty


def empty_basic(s):
    if s.content.has_project:
        yield Item(title="my-project", description="Just created", icon="folder", variant="outline", actions=[
            Button("Delete", size="sm", variant="outline", on_click=ContentState.remove_project)])  # fmt: skip
        return
    yield Empty(
        Button("New project", icon="plus", on_click=ContentState.add_project),
        icon="folder-open",
        title="No projects yet",
        description="Create the first project to get started.",
    )


def empty_search():
    yield Empty(
        Button("Clear filters", variant="outline"),
        icon="search-x",
        title="Nothing found",
        description="No order matches “overdue”. Try another term.",
    )


def empty_plain():
    yield Empty(icon="inbox", title="Inbox empty")


@docs("content", "Empty")
def empty_page(s):
    yield page(
        "Empty",
        "Empty state: what to show when there is nothing yet, with a way out of it.",
        demo(empty_basic, "With an action", "The children (a button) go below the description.", width=30),
        demo(empty_search, "Search with no result", width=30),
        demo(empty_plain, "Minimal", "Just icon and title.", width=30),
        props={
            "icon": "Lucide icon on top.",
            "title": "The main line.",
            "description": "A short explanation.",
        },
    )


# ---------------------------------------------------------------- Skeleton


def skeleton_card():
    with Row(gap=3):
        yield Skeleton(width=12, height=12, css={"border-radius": "9999px"})
        with Column(gap=2):
            yield Skeleton(width=48, height=4)
            yield Skeleton(width=32, height=4)


def skeleton_load(s):
    yield Button("Load profile", variant="outline", loading=s.content.loading, on_click=ContentState.load)
    if s.content.loaded:
        with Row(gap=3):
            yield Avatar(src=AVATAR, name="Ann Smith")
            with Column(gap=0):
                yield Text("Ann Smith", weight="medium")
                yield Text("ann@example.com", muted=True, size="sm")
    else:
        with Row(gap=3):
            yield Skeleton(width=10, height=10, css={"border-radius": "9999px"})
            with Column(gap=2):
                yield Skeleton(width=32, height=4)
                yield Skeleton(width=44, height=4)


def skeleton_blocks():
    with Column(gap=2, width="100%"):
        yield Skeleton(height=32)
        yield Skeleton(height=4)
        yield Skeleton(width="60%", height=4)


@docs("content", "Skeleton")
def skeleton_page(s):
    yield page(
        "Skeleton",
        "A pulsing block that holds the place of the content while it loads.",
        demo(skeleton_load, "Default", "The `async` handler swaps the skeleton for the content when it finishes."),
        demo(skeleton_card, "Profile", "`width` and `height` use the scale (4 = 1rem); round it with `css`."),
        demo(skeleton_blocks, "Card", "Without `width` it fills the whole row.", width=22),
        props={
            "width": "Width: a scale number or CSS.",
            "height": "Height: a scale number or CSS.",
        },
    )


# ---------------------------------------------------------------- Alert


def alert_tones():
    with Column(gap=3, width="100%"):
        yield Alert("All good", "Yesterday's backup finished with no errors.", tone="success", icon="circle-check")
        yield Alert("New version", "0.0.14 is now available to install.", tone="info", icon="info")
        yield Alert(
            "Almost out of space", "4% of the disk is left; clear old files.", tone="warning", icon="triangle-alert"
        )
        yield Alert("Payment failed", "The card ending in 4242 was declined.", tone="destructive", icon="circle-x")


def alert_basic():
    yield Alert("Tip", "Press Ctrl+K to search on any screen.", icon="lightbulb")


def alert_closable(s):
    if s.content.alert_open:
        yield Alert(
            "Invite sent", "Ann will get the link by email.", tone="info", icon="info",
            on_close=ContentState.close_alert, key="alert-close",
        )  # fmt: skip
    else:
        yield Button("Show again", variant="outline", size="sm", on_click=ContentState.reopen_alert)


def alert_markup():
    yield Alert("Use `uv sync`", "Installs the **project** dependencies; see the [docs](https://docs.astral.sh/uv/).")


def alert_title_only():
    yield Alert(text="Your changes were saved.", tone="success", icon="check")


@docs("content", "Alert")
def alert_page(s):
    yield page(
        "Alert",
        "A fixed notice inside the page, with a tone and an icon. For a notice that disappears by itself, use `toast`.",
        demo(alert_tones, "Tones", "`tone` picks the color; `icon` the drawing.", width=34),
        demo(alert_basic, "Default", width=34),
        demo(alert_title_only, "Text only", width=34),
        demo(
            alert_closable,
            "With a close button",
            "`on_close=` shows the ×; the handler decides what goes away.",
            width=34,
        ),
        demo(
            alert_markup,
            "Inline markup",
            "Title and text accept `code`, **bold**, *italic* and links.",
            width=34,
        ),
        props={
            "title": "The first line, highlighted.",
            "text": "The explanation.",
            "tone": "`default`, `info`, `success`, `warning` or `destructive`.",
            "icon": "Lucide icon on the left.",
            "on_close": "Handler of the × button; without it the notice has no button.",
            "close_label": "Button name for screen readers (default: Close notice).",
        },
    )


# ---------------------------------------------------------------- Banner


def banner_closable(s):
    if s.content.banner_open:
        yield Banner(
            "New version available: 0.0.14 brings themes and shortcuts.",
            tone="info", icon="sparkles", on_close=ContentState.close_banner, width="100%",
        )  # fmt: skip
    else:
        yield Button("Show the notice again", variant="outline", size="sm", on_click=ContentState.reopen_banner)


def banner_tones():
    with Column(gap=2, width="100%"):
        yield Banner("Maintenance scheduled for Sunday at 3 am.", tone="warning", icon="wrench")
        yield Banner("You are in the test environment.", tone="default", icon="flask-conical")
        yield Banner("No connection to the server.", tone="destructive", icon="wifi-off")


@docs("content", "Banner")
def banner_page(s):
    yield page(
        "Banner",
        "A notice strip at the top of the page, with the `Alert` tone. With `on_close` the user can dismiss it.",
        demo(
            banner_closable,
            "Dismissible",
            "`on_close` shows the X; the state decides whether the banner exists.",
            width=40,
        ),
        demo(banner_tones, "Tones", width=40),
        props={
            "text": "The message.",
            "tone": "`default`, `info`, `success`, `warning` or `destructive`.",
            "icon": "Lucide icon on the left.",
            "on_close": "Handler of the close button; without it the button does not show.",
        },
    )


# ---------------------------------------------------------------- Progress


def progress_basic(s):
    with Column(gap=3, width="100%"):
        yield Progress(s.content.progress)
        with Row(justify="between"):
            yield Text(f"{s.content.progress}%", size="sm", muted=True)
            with Row(gap=2):
                yield Button(icon="minus", size="sm", variant="outline", on_click=ContentState.less, tooltip="Less")
                yield Button(icon="plus", size="sm", variant="outline", on_click=ContentState.more, tooltip="More")


def progress_upload(s):
    with Column(gap=3, width="100%"):
        yield Progress(s.content.progress)
        yield Button("Upload file", icon="upload", loading=s.content.running, on_click=ContentState.run_progress)


def progress_labeled(s):
    yield Progress(s.content.progress, label="File upload", show_value=True)


def progress_indeterminate():
    with Column(gap=2, width="100%"):
        yield Text("Preparing the environment...", size="sm", muted=True)
        yield Progress()


@docs("content", "Progress")
def progress_page(s):
    yield page(
        "Progress",
        "A progress bar from 0 to 100. With no value, it is indeterminate.",
        demo(progress_basic, "Default", "The buttons change the value in the state.", width=26),
        demo(progress_upload, "With a task", "An `async` handler advances the value at each `await`.", width=26),
        demo(
            progress_labeled,
            "With a percentage",
            "`show_value=True` writes the value; `label=` names the bar.",
            width=26,
        ),
        demo(progress_indeterminate, "Indeterminate", "`Progress()` with no value, when the end is unknown.", width=26),
        props={
            "value": "From 0 to `max`; `None` makes the bar indeterminate.",
            "max": "The value that means 100%.",
            "label": "Bar name for screen readers.",
            "show_value": "Shows the percentage beside the bar.",
        },
    )


# ---------------------------------------------------------------- Spinner


def spinner_basic():
    with Row(gap=3):
        yield Spinner()
        yield Text("Loading...", muted=True)


def spinner_button():
    with Row(gap=3):
        yield Button("Saving", loading=True)
        yield Button("Send", variant="outline", loading=True, disabled=True)


def spinner_block():
    with Card(width="100%"):
        yield Empty(Spinner(), title="Syncing", description="This takes only a few seconds.")


@docs("content", "Spinner")
def spinner_page(s):
    yield page(
        "Spinner",
        "A circular loading indicator, with `role=status` for screen readers.",
        demo(spinner_basic, "Default"),
        demo(spinner_button, "In a button", "`Button(loading=True)` already brings the spinner."),
        demo(spinner_block, "In a block", "Inside an `Empty`, to fill an area.", width=24),
        props={"label": "The text read by screen readers (default `Loading`)."},
    )


# ---------------------------------------------------------------- Timeline


def timeline_basic():
    yield Timeline(
        [
            ("Order confirmed", "Payment approved on the card.", "09:12"),
            ("Picking", "The warehouse picked the 3 items.", "10:40"),
            ("Shipped", "Tracking code TRK123456789.", "14:05"),
            ("Delivered", "Received by Ann Smith.", "Yesterday, 16:30"),
        ]
    )


def timeline_short():
    yield Timeline([("Account created", "", "03/12"), ("First project", "", "03/14"), ("Pro plan", "", "04/02")])


def timeline_tones():
    yield Timeline(
        [
            ("Build finished", "42 tests passed.", "10:02", {"icon": "check", "tone": "success"}),
            (
                "Slowness warning",
                "The images step took 3 min.",
                "10:05",
                {"icon": "triangle-alert", "tone": "warning"},
            ),
            ("Production deploy", "Version 0.0.22.", "10:09", {"icon": "rocket", "tone": "info"}),
            (
                "Healthcheck failed",
                "Rolled back to the previous version.",
                "10:11",
                {"icon": "x", "tone": "destructive"},
            ),
        ]
    )


@docs("content", "Timeline")
def timeline_page(s):
    yield page(
        "Timeline",
        "Events in order, each with a title, text and time.",
        demo(timeline_basic, "Default", "`items` is a list of `(title, text, time)`.", width=30),
        demo(timeline_short, "Title and date only", "Empty text makes the event leaner.", width=30),
        demo(
            timeline_tones,
            "Icon and tone",
            'A 4th item `{"icon":, "tone":}` (success, warning, info, destructive).',
            width=30,
        ),
        props={
            "items": 'List of `(title, text, time)` (text and time optional), with a 4th item `{"icon": name, '
            '"tone": tone}` or a dict `{"title":, "text":, "time":, "icon":, "tone":}`.'
        },
    )


# ---------------------------------------------------------------- Stepper

STEPS = [("Account", "Your details"), ("Plan", "Pick one"), ("Payment", "Card or transfer"), ("Done", "Welcome")]


def stepper_basic(s):
    with Column(gap=4, width="100%"):
        yield Stepper(STEPS, current=ContentState.step)
        with Row(gap=2, justify="end"):
            yield Button("Back", variant="outline", on_click=ContentState.prev_step, disabled=s.content.step == 0)
            yield Button("Continue", on_click=ContentState.next_step, disabled=s.content.step == 3)


def stepper_plain():
    yield Stepper(["Cart", "Delivery", "Payment"], current=1)


def stepper_vertical(s):
    with Row(gap=6, align="start"):
        yield Stepper(
            STEPS, current=ContentState.step_v, orientation="vertical", error=2 if s.content.step_error else None
        )
        yield Button(
            "Remove the error" if s.content.step_error else "Mark error on Payment",
            variant="outline", size="sm", on_click=ContentState.toggle_step_error,
        )  # fmt: skip


@docs("content", "Stepper")
def stepper_page(s):
    yield page(
        "Stepper",
        "The steps of a wizard. `current` marks where the user is; the previous ones are completed.",
        demo(
            stepper_basic,
            "With navigation",
            "`steps` accepts `(title, support)`; the buttons change `current`.",
            width=40,
        ),
        demo(stepper_plain, "Titles only", "A list of texts is enough.", width=40),
        demo(stepper_vertical, "Vertical with an error", '`orientation="vertical"`; `error=` marks a step.', width=40),
        props={
            "steps": "List of titles or of `(title, support)`.",
            "current": "The active step (0 is the first). Accepts a state field: with it, clicking a step selects it.",
            "on_change": "Handler that receives the index of the clicked step; turns the steps into buttons.",
            "orientation": "`horizontal` (default) or `vertical`.",
            "error": "Index of the step with an error (or `None`).",
        },
    )


# ---------------------------------------------------------------- Item


def item_basic(s):
    invited = s.content.notified
    yield Item(
        title="Ann Smith", description="ann@example.com", icon="user",
        actions=[Button("Invited" if invited else "Invite", size="sm", variant="outline", disabled=invited,
                        on_click=ContentState.notify)], variant="outline", width="100%",
    )  # fmt: skip
    if invited:
        yield Button("Undo invite", variant="ghost", size="sm", on_click=ContentState.undo_notify)


def item_variants():
    with Column(gap=2, width="100%"):
        yield Item(title="Default", description="No border or background.", icon="file")
        yield Item(title="Outline", description="With a border.", icon="file", variant="outline")
        yield Item(title="Muted", description="With a soft background.", icon="file", variant="muted")
        yield Item(title="Small", icon="file", variant="outline", size="sm")


def item_list(s):
    with ItemGroup(width="100%"):
        for i, (name, role, src) in enumerate(
            (
                ("Ann Smith", "Design", AVATAR),
                ("Ben Lee", "Backend", AVATAR_WARM),
                ("Cara Dunn", "Data", AVATAR_GREEN),
            )
        ):
            if i:
                yield Separator()
            yield Item(
                title=name, description=role, media=Avatar(src=src, name=name),
                on_click=ContentState.pick_item, value=name,
            )  # fmt: skip
    yield Text(f"Picked: {s.content.item_pick or 'nobody'}", muted=True, size="sm")


@docs("content", "Item")
def item_doc(s):
    yield page(
        "Item",
        "A list row with media, title, description and actions. Suits people, files, settings.",
        demo(item_basic, "Default", "`icon`, `title`, `description` and `actions` build the row.", width=34),
        demo(item_variants, "Variants and size", "`variant` and `size` adjust the look.", width=30),
        demo(
            item_list,
            "Clickable list",
            "`ItemGroup` groups the items; a `Separator()` between them becomes the divider.",
            width=30,
        ),
        props={
            "title": "The first line, highlighted.",
            "description": "The supporting line.",
            "icon": "Lucide icon in a bordered square.",
            "media": "A component (an `Avatar`, an `Image`) instead of the icon.",
            "actions": "List of components aligned to the right.",
            "variant": "`default`, `outline` or `muted`.",
            "size": "`default` or `sm`.",
            "on_click": "Makes the item clickable (Enter and Space too).",
            "value": "What the handler receives.",
        },
        also=("ItemGroup",),
    )


# ---------------------------------------------------------------- DescriptionList

ACCOUNT = {"Name": "Ann Smith", "Email": "ann@example.com", "Plan": "Pro", "Since": "03/12/2024"}


def descriptions_horizontal():
    yield DescriptionList(ACCOUNT, width="100%")


def descriptions_vertical():
    yield DescriptionList(ACCOUNT, orientation="vertical")


def descriptions_card():
    with Card(title="Order details", description="Order #1042", width="100%"):
        yield DescriptionList(
            [("Status", "Shipped"), ("Total", "$1,299.90"), ("Delivery", "Courier, 3 business days")],
        )


@docs("content", "DescriptionList")
def description_list_page(s):
    yield page(
        "DescriptionList",
        "Label and value pairs in a `<dl>`: the data of an account, an order, a file.",
        demo(descriptions_horizontal, "Horizontal", "The label sits beside the value. Accepts a dict.", width=30),
        demo(descriptions_vertical, "Vertical", '`orientation="vertical"` stacks label and value.'),
        demo(descriptions_card, "In a card", "Also accepts a list of pairs.", width=30),
        props={
            "items": "A dict or a list of `(label, value)` pairs.",
            "orientation": "`horizontal` (default) or `vertical`.",
        },
    )


# ---------------------------------------------------------------- RelativeTime

NOW = datetime(2026, 12, 19, 14, 30)


def relative_past():
    ago = {"just now": timedelta(seconds=20), "minutes": timedelta(minutes=3), "hours": timedelta(hours=5)}
    ago |= {"days": timedelta(days=9), "months": timedelta(days=75)}
    with Column(gap=2):
        for label, delta in ago.items():
            with Row(gap=3):
                yield Text(label, muted=True, size="sm", width=24)
                yield RelativeTime(NOW - delta, now=NOW)


def relative_future():
    with Row(gap=3):
        yield Text("Meeting", weight="medium")
        yield RelativeTime(NOW + timedelta(hours=2), now=NOW)
        yield Text("·", muted=True)
        yield Text("Invoice", weight="medium")
        yield RelativeTime(NOW + timedelta(days=4), now=NOW)


def relative_live(s):
    with Row(gap=3):
        yield Text("Saved")
        yield RelativeTime(s.content.saved_at)
        yield Button("Save now", size="sm", variant="outline", on_click=ContentState.save)


@docs("content", "RelativeTime")
def relative_time_page(s):
    yield page(
        "RelativeTime",
        "A date like “3 min ago”. The full date shows on hover.",
        demo(relative_past, "In the past", "`now=` fixes the “now”, which helps in tests.", width=24),
        demo(relative_future, "In the future", "Dates ahead become “in 2 h”.", width=30),
        demo(relative_live, "With state", "The text is computed when it is built; save again and see “just now”."),
        props={
            "when": "The date (`datetime`).",
            "now": "The reference “now”; without it, the clock is used.",
        },
    )
