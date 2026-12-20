"""Actions: Button, ButtonGroup, Toggle, ToggleGroup, Link and Fab."""

from __future__ import annotations

import asyncio

from ardor import (
    Badge,
    Button,
    ButtonGroup,
    Column,
    Fab,
    Input,
    Link,
    Row,
    Select,
    Separator,
    State,
    Text,
    Toggle,
    ToggleGroup,
    confirm,
    toast,
)

from ..kit import demo, page
from ..registry import docs


class ActionsState(State):
    clicks: int = 0
    saving: bool = False
    project: bool = True
    bold: bool = False
    italic: bool = True
    pinned: bool = False
    align: str | None = "left"
    formats: tuple[str, ...] = ("bold",)
    layout: str | None = "grid"
    view: str = "month"
    period: str | None = "month"
    fab_clicks: int = 0
    link_clicks: int = 0
    span: str = "week"
    playing: bool = False

    def click(self) -> None:
        self.clicks += 1

    def toggle_play(self) -> None:
        self.playing = not self.playing

    async def save(self) -> None:
        self.saving = True
        await asyncio.sleep(1.5)
        self.saving = False
        toast("Changes saved", tone="success")

    def ask_delete(self) -> None:
        confirm(
            "The project and its files are gone for good.",
            ActionsState.delete,
            title="Delete the project?",
            yes="Delete",
            destructive=True,
        )

    def delete(self) -> None:
        self.project = False
        toast("Project deleted", tone="destructive")

    def restore(self) -> None:
        self.project = True

    def new_fab(self) -> None:
        self.fab_clicks += 1

    def to_top(self) -> None:
        toast("Back to the top")

    def pick_span(self, span: str) -> None:
        self.span = span

    def link_pick(self, name: str) -> None:
        self.link_clicks += 1
        toast(f"You opened {name}")


# ---------------------------------------------------------------- Button


def button_basic(s):
    with Row(gap=3):
        yield Button("Count", on_click=ActionsState.click)
        yield Text(f"{s.actions.clicks} clicks", muted=True, size="sm")


def button_variants(s):
    with Row(wrap=True, gap=2, justify="center"):
        yield Button("Default")
        yield Button("Primary", variant="primary")
        yield Button("Secondary", variant="secondary")
        yield Button("Outline", variant="outline")
        yield Button("Ghost", variant="ghost")
        yield Button("Destructive", variant="destructive")
        yield Button("Link", variant="link")


def button_sizes(s):
    with Row(gap=3, align="center"):
        yield Button("Small", size="sm", variant="outline")
        yield Button("Medium", variant="outline")
        yield Button("Large", size="lg", variant="outline")


def button_icons(s):
    with Row(gap=3, align="center", wrap=True, justify="center"):
        yield Button("New", icon="plus")
        yield Button("Next", icon_right="arrow-right", variant="outline")
        yield Button(icon="settings", variant="outline", tooltip="Settings")
        yield Button(icon="trash-2", variant="destructive", size="sm", tooltip="Delete")


def button_tooltip(s):
    yield Button(
        icon="pause" if s.actions.playing else "play",
        variant="outline",
        tooltip="Pause" if s.actions.playing else "Play",
        on_click=ActionsState.toggle_play,
    )


def button_loading(s):
    with Row(gap=3, align="center", wrap=True, justify="center"):
        yield Button("Save", icon="save", loading=s.actions.saving, on_click=ActionsState.save)
        yield Button("Unavailable", variant="secondary", disabled=True)
        yield Button("No permission", variant="outline", icon="lock", disabled=True)


def button_confirm(s):
    if s.actions.project:
        yield Button("Delete project", icon="trash-2", variant="destructive", on_click=ActionsState.ask_delete)
    else:
        with Row(gap=3, align="center"):
            yield Text("Project deleted.", muted=True)
            yield Button("Undo", variant="outline", on_click=ActionsState.restore)


@docs("actions", "Button")
def button(s):
    yield page(
        "Button",
        "Triggers an action. Seven variants, three sizes, icons and a loading state.",
        demo(button_basic, "Default", "`on_click` takes a State method; the handler runs in Python."),
        demo(
            button_variants, "Variants", "`variant` sets the visual weight: one primary per screen, the rest lighter."
        ),
        demo(button_sizes, "Sizes"),
        demo(
            button_icons,
            "With icon",
            "`icon` and `icon_right` take Lucide names; with no text it becomes an icon button.",
        ),
        demo(
            button_tooltip,
            "Icon only",
            "The tooltip is also the accessible name and follows the state (Play, Pause).",
        ),
        demo(button_loading, "Loading and disabled", "An `async` handler writes the state at each `await`."),
        demo(
            button_confirm,
            "Destructive action",
            "`confirm` opens the dialog and only calls the handler if the user accepts.",
        ),
        props={
            "text": "The label. Empty with `icon`, it becomes an icon-only button.",
            "on_click": "Handler called on click. Receives `value` if given.",
            "value": "What the handler receives: per-item actions without a lambda.",
            "variant": "The visual weight of the button.",
            "size": "Height and spacing.",
            "icon": "Lucide icon before the text.",
            "icon_right": "Lucide icon after the text.",
            "tooltip": "Hover hint. On an icon-only button it is also the accessible name, and follows changes.",
            "aria_label": "Accessible name of an icon-only button; wins over `tooltip`.",
            "disabled": "Turns the button off.",
            "loading": "Shows a spinner and ignores clicks.",
            "submit": "Inside a `Form`, submits the form.",
        },
    )


# ---------------------------------------------------------------- ButtonGroup


def group_basic(s):
    with ButtonGroup(label="Period"):
        for span, label in (("day", "Day"), ("week", "Week"), ("month", "Month")):
            variant = "secondary" if s.actions.span == span else "outline"
            yield Button(label, variant=variant, on_click=ActionsState.pick_span, value=span, key=span)
    yield Text(f"Period: {s.actions.span}", muted=True, size="sm")


def group_vertical(s):
    with ButtonGroup(orientation="vertical", label="Actions"):
        yield Button("Copy", icon="copy", variant="outline")
        yield Button("Move", icon="folder-input", variant="outline")
        yield Button("Delete", icon="trash-2", variant="outline")


def group_mixed(s):
    with ButtonGroup(label="Search"):
        yield Input(s.inputs.search, placeholder="Search...")
        yield Button(icon="search", variant="outline", tooltip="Search")


def group_select(s):
    with ButtonGroup(label="Export"):
        yield Button("Export", variant="outline")
        yield Separator()
        yield Select(ActionsState.period, [("day", "Today"), ("month", "Month"), ("year", "Year")])


@docs("actions", "ButtonGroup")
def button_group(s):
    yield page(
        "ButtonGroup",
        "Controls joined on one edge: buttons, fields, selects and separators.",
        demo(group_basic, "Default"),
        demo(group_vertical, "Vertical", '`orientation="vertical"` stacks the buttons.'),
        demo(group_mixed, "With a field", "An `Input` and a `Button` share one edge.", width=22),
        demo(group_select, "With select and separator"),
        props={
            "orientation": "`horizontal` (default) or `vertical`.",
            "label": "Group name for screen readers.",
        },
    )


# ---------------------------------------------------------------- Toggle


def toggle_icons(s):
    with Row(gap=2):
        yield Toggle(ActionsState.bold, icon="bold", tooltip="Bold")
        yield Toggle(ActionsState.italic, icon="italic", tooltip="Italic")
    yield Text(f"Bold: {'yes' if s.actions.bold else 'no'}. Italic: {'yes' if s.actions.italic else 'no'}.",
               muted=True, size="sm")  # fmt: skip


def toggle_label(s):
    yield Toggle(ActionsState.pinned, "Pin to top", icon="pin")


def toggle_disabled(s):
    with Row(gap=2):
        yield Toggle(False, icon="underline", disabled=True, tooltip="Unavailable")
        yield Toggle(True, "On", disabled=True)


@docs("actions", "Toggle")
def toggle(s):
    yield page(
        "Toggle",
        "A button that stays pressed. Binds to a boolean state field.",
        demo(toggle_icons, "Icon only", "`Toggle(State.field)` reads and writes by itself, no handler."),
        demo(toggle_label, "With text"),
        demo(toggle_disabled, "Disabled"),
        props={
            "target": "A boolean field (`State.field`) or a plain value with `on_change`.",
            "label": "The button text.",
            "icon": "Lucide icon.",
            "on_change": "Handler that receives the new value; replaces the automatic write.",
            "disabled": "Turns the toggle off.",
        },
    )


# ---------------------------------------------------------------- ToggleGroup


def togglegroup_single(s):
    yield ToggleGroup(
        ActionsState.align,
        [("left", "Left", "align-left"), ("center", "Center", "align-center"), ("right", "Right", "align-right")],
        label="Alignment",
    )
    yield Text(f"Alignment: {s.actions.align or 'none'}", muted=True, size="sm")


def togglegroup_required(s):
    yield ToggleGroup(ActionsState.view, [("day", "Day"), ("month", "Month"), ("year", "Year")], required=True)
    yield Text(f"View: {s.actions.view}", muted=True, size="sm")


def togglegroup_multi(s):
    yield ToggleGroup(
        ActionsState.formats,
        [("bold", "Bold", "bold"), ("italic", "Italic", "italic"), ("underline", "Underline", "underline")],
        multi=True,
        label="Format",
    )
    yield Text(f"Selected: {', '.join(s.actions.formats) or 'none'}", muted=True, size="sm")


def togglegroup_text(s):
    yield ToggleGroup(ActionsState.layout, [("list", "List"), ("grid", "Grid"), ("board", "Board")])


def togglegroup_disabled(s):
    yield ToggleGroup("list", [("list", "List"), ("grid", "Grid")], disabled=True)


@docs("actions", "ToggleGroup")
def toggle_group(s):
    yield page(
        "ToggleGroup",
        "A group of toggles, like a segmented control: one choice or several.",
        demo(
            togglegroup_single,
            "One choice",
            "The value is the option's; clicking the active one clears it (the value becomes `None`).",
        ),
        demo(
            togglegroup_required,
            "Required choice",
            'With `required=True`, clicking the active option does not clear it, like Radix `type="single"`.',
        ),
        demo(togglegroup_multi, "Several choices", "With `multi=True` the value is a tuple."),
        demo(togglegroup_text, "Text only"),
        demo(togglegroup_disabled, "Disabled"),
        props={
            "target": "The field with the choice (or the tuple, with `multi`).",
            "options": "List of `(value, label)` or `(value, label, icon)`.",
            "multi": "Allows several; the value becomes a tuple.",
            "required": "Exactly one choice: clicking the active option does not clear it.",
            "label": "Group name for screen readers.",
            "on_change": "Handler that receives the value; replaces the automatic write.",
            "disabled": "Turns all off.",
        },
    )


# ---------------------------------------------------------------- Link


def link_external(s):
    with Row(gap=4):
        yield Link("Documentation", href="https://ui.shadcn.com")
        yield Link("Repository", href="https://github.com")


def link_handler(s):
    with Column(gap=2, align="center"):
        with Row(gap=4):
            yield Link("Open orders", on_click=ActionsState.link_pick, value="Orders")
            yield Link("Open customers", on_click=ActionsState.link_pick, value="Customers")
        yield Text(f"{s.actions.link_clicks} opens", muted=True, size="sm")


def link_page(s):
    with Row(gap=2, align="center"):
        yield Text("Want to see the buttons?", muted=True)
        yield Link("Go to Button", to="button")


@docs("actions", "Link")
def link(s):
    yield page(
        "Link",
        "Text that leads somewhere: an address, an app page or a handler.",
        demo(
            link_external,
            "Address",
            "`href` opens in the browser, in another tab. Only http, https, mailto, anchors and paths.",
        ),
        demo(link_handler, "With a handler", "`on_click` and `value` do whatever action you want."),
        demo(link_page, "Another page", '`to="button"` navigates between the `App(pages=...)` pages.'),
        props={
            "text": "The link text.",
            "href": "External address. Unsafe schemes (`javascript:`) raise an error.",
            "on_click": "Handler for internal actions.",
            "value": "What the handler receives.",
            "to": "A page of `App(pages=...)`, instead of `on_click`.",
        },
    )


# ---------------------------------------------------------------- Fab

FAB_BOX = {"position": "relative", "width": "100%", "height": "9rem", "transform": "translateZ(0)"}


def fab_basic(s):
    # the transform on the container pins the button (fixed to the window) to the demo stage
    with Column(css=FAB_BOX, align="center", justify="center"):
        yield Text(f"{s.actions.fab_clicks} items created", muted=True)
        yield Fab("plus", "New item", on_click=ActionsState.new_fab)


def fab_icons(s):
    with Column(css=FAB_BOX, align="center", justify="center"):
        yield Badge("Hover the button", tone="outline")
        yield Fab("message-circle", "Open the chat", on_click=ActionsState.new_fab)


def fab_toast(s):
    with Column(css=FAB_BOX, align="center", justify="center"):
        yield Text("A click shows a notice.", muted=True)
        yield Fab("arrow-up", "Back to top", on_click=ActionsState.to_top)


@docs("actions", "Fab")
def fab(s):
    yield page(
        "Fab",
        "A round button pinned to the bottom right corner of the window, for the main action of the screen.",
        demo(fab_basic, "Default", "In a real app it sits in the window corner; here the stage holds it."),
        demo(fab_icons, "Another icon"),
        demo(fab_toast, "With a notice"),
        props={
            "icon": "Lucide icon name.",
            "label": "Read by screen readers and shown as a hint.",
            "on_click": "Handler called on click.",
            "value": "What the handler receives.",
        },
    )
