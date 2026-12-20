"""Overlays: Dialog, Sheet, Drawer, Popover, Tooltip, HoverCard, menus and CommandPalette."""

from __future__ import annotations

from ardor import (
    Avatar,
    Badge,
    Button,
    Card,
    Column,
    CommandPalette,
    ContextMenu,
    Dialog,
    Drawer,
    DropdownMenu,
    Field,
    HoverCard,
    Input,
    Menubar,
    MenubarMenu,
    MenuCheck,
    MenuItem,
    MenuLabel,
    MenuRadio,
    MenuSeparator,
    MenuSub,
    Popover,
    Row,
    Sheet,
    Slider,
    State,
    Switch,
    Text,
    Tooltip,
    toast,
)

from ..kit import demo, page
from ..registry import docs

SIDES = (("left", "Left", "panel-left"), ("top", "Top", "panel-top"), ("right", "Right", "panel-right"))
CONTEXT_BOX = {
    "width": "100%",
    "height": "8rem",
    "border": "1px dashed color-mix(in oklab, var(--muted-foreground) 45%, transparent)",
    "border-radius": "var(--radius)",
}


class OverlayState(State):
    dialog: bool = False
    danger: bool = False
    edit: bool = False
    name: Field = Field("Mary Smith")
    saved_name: str = "Mary Smith"
    sheet: bool = False
    side: str = "right"
    notify: bool = True
    drawer: bool = False
    stock: bool = True
    price: int = 80
    width: int = 60
    palette: bool = False
    palette_calls: bool = False
    typed: str = ""
    picked: str = ""
    bookmarked: bool = False
    removed: bool = False
    grid: bool = True
    ruler: bool = False
    layout: str = "list"
    big: bool = False
    big_size: str = "lg"
    locked: bool = False
    panel: bool = False
    panel_size: str = "md"
    lock_sheet: bool = False

    def open_big(self, size: str) -> None:
        self.big_size = size
        self.big = True

    def close_big(self) -> None:
        self.big = False

    def open_locked(self) -> None:
        self.locked = True

    def close_locked(self) -> None:
        self.locked = False
        toast("Confirmed", tone="success")

    def open_panel(self, size: str) -> None:
        self.panel_size = size
        self.panel = True

    def open_lock_sheet(self) -> None:
        self.lock_sheet = True

    def close_lock_sheet(self) -> None:
        self.lock_sheet = False

    def open_dialog(self) -> None:
        self.dialog = True

    def close_dialog(self) -> None:
        self.dialog = False

    def accept(self) -> None:
        self.dialog = False
        toast("Terms accepted", tone="success")

    def open_danger(self) -> None:
        self.danger = True

    def close_danger(self) -> None:
        self.danger = False

    def delete_account(self) -> None:
        self.danger = False
        toast("Account deleted", tone="destructive", description="The data disappears in 30 days.")

    def open_edit(self) -> None:
        self.name = Field(self.saved_name)
        self.edit = True

    def save_name(self) -> None:
        self.saved_name = self.name.value.strip() or self.saved_name
        self.edit = False
        toast("Name updated", description=self.saved_name)

    def open_sheet(self, side: str) -> None:
        self.side = side
        self.sheet = True

    def save_sheet(self) -> None:
        self.sheet = False
        toast("Settings saved", tone="success")

    def open_drawer(self) -> None:
        self.drawer = True

    def apply_filters(self) -> None:
        self.drawer = False
        toast("Filters applied", description=f"Up to ${self.price}" + (", in stock only" if self.stock else ""))

    def pick(self, name: str) -> None:
        self.picked = name
        toast(name)

    def open_palette(self) -> None:
        self.palette = True

    def open_palette_calls(self) -> None:
        self.palette_calls = True

    def set_typed(self, text: str) -> None:
        self.typed = text

    def call(self, number: str) -> None:
        self.picked = f"call {number}"
        toast(f"Calling {number}")

    def toggle_bookmark(self) -> None:
        self.bookmarked = not self.bookmarked

    def remove(self) -> None:
        self.removed = True
        toast("Item removed", tone="destructive")

    def restore(self) -> None:
        self.removed = False


# ---------------------------------------------------------------- Dialog


def dialog_basic(s):
    yield Button("View terms", variant="outline", on_click=OverlayState.open_dialog)
    with Dialog(
        open=OverlayState.dialog, title="Terms of use", description="Read before continuing. It takes a minute."
    ):
        yield Text("You agree to use ardor for lawful purposes only and to keep your access key secret.")
        with Row(justify="end", gap=2):
            yield Button("Not now", variant="ghost", on_click=OverlayState.close_dialog)
            yield Button("Accept", variant="primary", on_click=OverlayState.accept)


def dialog_danger(s):
    yield Button("Delete account", variant="destructive", icon="trash-2", on_click=OverlayState.open_danger)
    with Dialog(
        open=OverlayState.danger,
        title="Delete the account?",
        description="This action cannot be undone. The projects and keys go with it.",
    ):
        yield Row(
            Button("Cancel", variant="outline", on_click=OverlayState.close_danger),
            Button("Delete", variant="destructive", on_click=OverlayState.delete_account),
            justify="end",
            gap=2,
        )


def dialog_form(s):
    yield Row(Text("Name:", muted=True), Text(s.overlay.saved_name, weight="medium"), gap=2)
    yield Button("Edit name", icon="pencil", variant="outline", on_click=OverlayState.open_edit)
    with Dialog(open=OverlayState.edit, title="Edit name", description="Shown on your profile."):
        yield Input(s.overlay.name, label="Full name", on_submit=OverlayState.save_name)
        with Row(justify="end", gap=2):
            yield Button("Save", variant="primary", on_click=OverlayState.save_name)


def dialog_size(s):
    with Row(gap=2, wrap=True, justify="center"):
        for size in ("sm", "md", "lg", "xl", "full"):
            yield Button(size, variant="outline", on_click=OverlayState.open_big, value=size, key=size)
    with Dialog(
        open=OverlayState.big,
        size=s.overlay.big_size,
        title=f"Window {s.overlay.big_size}",
        description="The width changes with `size`.",
    ):
        yield Text("The content adjusts; with `full` the window takes almost the whole screen.")
        yield Row(Button("Close", on_click=OverlayState.close_big), justify="end")


def dialog_locked(s):
    yield Button("Accept the policy", variant="outline", on_click=OverlayState.open_locked)
    with Dialog(
        open=OverlayState.locked,
        dismissable=False,
        title="Policy updated",
        description="Clicking outside and Esc do not close it: pick a button.",
    ):
        yield Row(
            Button("I have read and accept", variant="primary", on_click=OverlayState.close_locked), justify="end"
        )


@docs("overlay", "Dialog")
def dialog(s):
    yield page(
        "Dialog",
        "A modal window over the screen. Esc, a click on the backdrop or the close button turn the `open` field off.",
        demo(dialog_basic, "Default", "`open=State.field` binds the window to a boolean; a button turns it on."),
        demo(
            dialog_danger,
            "Destructive action",
            "For a ready-made question, `confirm()` does the same without building the dialog.",
        ),
        demo(dialog_form, "With form", "The fields inside write to the state as anywhere else."),
        demo(dialog_size, "Sizes", "`size`: `sm`, `md` (default), `lg`, `xl` and `full`."),
        demo(dialog_locked, "No outside close", "`dismissable=False`: only the buttons close it."),
        props={
            "size": "Width: `sm`, `md` (default), `lg`, `xl` or `full`.",
            "dismissable": "`False` stops closing by backdrop click and Esc; only the buttons close. Default `True`.",
            "open": "A boolean state field (`State.field`): turns the window on and off.",
            "title": "Window title.",
            "description": "Supporting text below the title.",
            "on_change": "Handler called on open or close; replaces the automatic write.",
        },
    )


# ---------------------------------------------------------------- Sheet


def sheet_sides(s):
    with Row(gap=2, wrap=True, justify="center"):
        for side, label, icon in SIDES:
            yield Button(label, icon=icon, variant="outline", on_click=OverlayState.open_sheet, value=side, key=side)
    yield Text(f"Email notices: {'on' if s.overlay.notify else 'off'}", muted=True, size="sm")
    with Sheet(
        open=OverlayState.sheet,
        side=s.overlay.side,
        title="Notifications",
        description="Choose what reaches you.",
    ):
        yield Switch(OverlayState.notify, "Email notices", description="One digest per day.")
        yield Button("Save", variant="primary", on_click=OverlayState.save_sheet)


def sheet_size(s):
    with Row(gap=2, wrap=True, justify="center"):
        for size in ("sm", "md", "lg", "xl", "full"):
            yield Button(size, variant="outline", on_click=OverlayState.open_panel, value=size, key=size)
        yield Button("No outside close", variant="outline", on_click=OverlayState.open_lock_sheet)
    with Sheet(open=OverlayState.panel, size=s.overlay.panel_size, title=f"Panel {s.overlay.panel_size}"):
        yield Text("The width changes with `size`.", muted=True)
    with Sheet(
        open=OverlayState.lock_sheet,
        dismissable=False,
        title="Finish before leaving",
        description="Clicking outside and Esc do not close it.",
    ):
        yield Button("Finish", variant="primary", on_click=OverlayState.close_lock_sheet)


@docs("overlay", "Sheet")
def sheet(s):
    yield page(
        "Sheet",
        "A panel that slides from an edge of the window, for details and settings without leaving the screen.",
        demo(sheet_sides, "Sides", '`side` takes `"right"` (default), `"left"`, `"top"` and `"bottom"`.'),
        demo(sheet_size, "Sizes", "`size` changes the width; `dismissable=False` lets only the buttons close it."),
        props={
            "size": "Width (height for `top`/`bottom`): `sm`, `md` (default), `lg`, `xl` or `full`.",
            "dismissable": "`False` stops closing by backdrop click and Esc; only the buttons close. Default `True`.",
            "open": "A boolean state field: turns the panel on and off.",
            "side": "The edge the panel comes from.",
            "title": "Panel title.",
            "description": "Supporting text below the title.",
            "on_change": "Handler called on open or close.",
        },
    )


# ---------------------------------------------------------------- Drawer


def drawer_basic(s):
    yield Button("Filters", icon="sliders-horizontal", variant="outline", on_click=OverlayState.open_drawer)
    yield Text(f"Up to ${s.overlay.price}" + (", in stock only" if s.overlay.stock else ""), muted=True, size="sm")
    with Drawer(open=OverlayState.drawer, title="Filters", description="Narrow the product list."):
        yield Switch(OverlayState.stock, "In stock only")
        yield Slider(OverlayState.price, min=10, max=200, label="Maximum price ($)")
        yield Button("Apply", variant="primary", on_click=OverlayState.apply_filters)


@docs("overlay", "Drawer")
def drawer(s):
    yield page(
        "Drawer",
        "A drawer that rises from the bottom edge, with the shadcn handle: the natural form of mobile panels.",
        demo(drawer_basic, "Default", "Closes with Esc, a backdrop click, dragging down or on apply."),
        props={
            "size": "Maximum height: sm, md (default), lg, xl or full.",
            "dismissable": "False: backdrop, Esc and dragging do not close it; only the buttons.",
            "content": "Width of the content column: sm, md (default), lg, xl or full.",
            "open": "A boolean state field: turns the drawer on and off.",
            "title": "Title.",
            "description": "Supporting text below the title.",
            "on_change": "Handler called on open or close.",
        },
    )


# ---------------------------------------------------------------- Popover


def popover_basic(s):
    with Column(align="center", gap=3, width="100%"):
        with Popover(trigger_text="Dimensions"):
            yield Text("Layer size", weight="medium")
            yield Slider(OverlayState.width, min=10, max=100, label=f"Width: {s.overlay.width}%")
        with Card(width=f"{s.overlay.width}%"):
            yield Text(f"Layer at {s.overlay.width}% of the width", muted=True, size="sm")


def popover_icon(s):
    with Popover(trigger_icon="info"):
        yield Text("Tip", weight="medium")
        yield Text("The popover closes with Esc or when you click outside it.", muted=True, size="sm")


@docs("overlay", "Popover")
def popover(s):
    yield page(
        "Popover",
        "A box attached to the trigger that opens on click. It fits any content, even fields.",
        demo(popover_basic, "Default", "The children are the content of the box."),
        demo(popover_icon, "Icon-only trigger"),
        props={
            "trigger_text": "The trigger button text.",
            "trigger_icon": "Lucide icon of the trigger (with or without text).",
        },
    )


# ---------------------------------------------------------------- Tooltip


def tooltip_basic(s):
    yield Tooltip(Button("Save", icon="save"), "Save (Ctrl+S)")


def tooltip_icons(s):
    with Row(gap=2):
        yield Tooltip(Button(icon="bold", variant="outline"), "Bold")
        yield Tooltip(Button(icon="italic", variant="outline"), "Italic")
        yield Tooltip(Button(icon="underline", variant="outline"), "Underline")


def tooltip_sides(s):
    with Row(gap=2, wrap=True, justify="center"):
        yield Tooltip(Button("Top", variant="outline"), "side='top'", side="top")
        yield Tooltip(Button("Bottom", variant="outline"), "side='bottom'", side="bottom")
        yield Tooltip(Button("Left", variant="outline"), "side='left'", side="left")
        yield Tooltip(Button("Right", variant="outline"), "side='right'", side="right")


def tooltip_align(s):
    with Row(gap=2, wrap=True, justify="center"):
        for align in ("start", "center", "end"):
            yield Tooltip(Button(f"align={align}", variant="outline"), f"align='{align}'", side="bottom", align=align)


def tooltip_delay(s):
    with Row(gap=2, wrap=True, justify="center"):
        yield Tooltip(Button("Instant", variant="outline"), "delay=0", delay=0)
        yield Tooltip(Button("Default (0.3 s)", variant="outline"), "delay=0.3")
        yield Tooltip(Button("Slow", variant="outline"), "delay=1", delay=1)


def tooltip_badge(s):
    yield Tooltip(Badge("Beta", tone="outline"), "May change without notice")


@docs("overlay", "Tooltip")
def tooltip(s):
    yield page(
        "Tooltip",
        "A short hint on mouse hover or keyboard focus of the component.",
        demo(tooltip_basic, "Default", "Hover over the button."),
        demo(tooltip_sides, "Sides", "`side` picks where the hint appears."),
        demo(tooltip_align, "Alignment", "`align` aligns the hint along the component; without space, it flips sides."),
        demo(tooltip_delay, "Delay", "`delay` in seconds; with Tab the hint opens at once. Esc closes it."),
        demo(tooltip_icons, "On icon buttons", "The usual way to name a button that has no text."),
        demo(tooltip_badge, "On any component"),
        props={
            "child": "The component that gets the hint.",
            "text": "The hint text.",
            "side": "Side of the hint: `top` (default), `bottom`, `left` or `right`.",
            "align": "Alignment along the component: `start`, `center` (default) or `end`.",
            "delay": "Seconds until it opens on hover (default 0.3). Keyboard focus opens it at once.",
        },
    )


# ---------------------------------------------------------------- HoverCard


def hovercard_basic(s):
    with HoverCard(Button("@ardor", variant="link")):
        yield Row(
            Avatar(name="Ardor UI"),
            Column(
                Text("@ardor", weight="medium"),
                Text("Desktop UI in Python, with the look of shadcn/ui.", muted=True, size="sm"),
                Text("Created in 2026", muted=True, size="xs"),
                gap=1,
            ),
            gap=3,
        )


def hovercard_text(s):
    with Row(gap=1, align="center"):
        yield Text("Reviewed by", muted=True)
        with HoverCard(Button("Ann Smith", variant="link", size="sm"), open_delay=0.2):
            yield Text("Ann Smith", weight="medium")
            yield Text("Engineering · Boston", muted=True, size="sm")


@docs("overlay", "HoverCard")
def hover_card(s):
    yield page(
        "HoverCard",
        "A preview card on mouse hover: it disappears on leave and makes no round trip to Python.",
        demo(hovercard_basic, "Default", "The first argument is the trigger; the `with` block fills the card."),
        demo(hovercard_text, "Short delay", "`open_delay` and `close_delay` are in seconds."),
        props={
            "trigger": "The component the mouse must touch.",
            "open_delay": "Seconds to wait before opening.",
            "close_delay": "Seconds to wait before closing.",
        },
    )


# ---------------------------------------------------------------- DropdownMenu


def dropdown_basic(s):
    yield DropdownMenu(
        "Account",
        trigger_icon="user",
        items=[
            MenuLabel("My account"),
            MenuItem("Profile", OverlayState.pick, "Profile opened", icon="user", shortcut="Ctrl+P", key="profile"),
            MenuItem("Invoices", OverlayState.pick, "Invoices opened", icon="credit-card"),
            MenuItem("Settings", OverlayState.pick, "Settings opened", icon="settings", shortcut="Ctrl+,"),
            MenuSeparator(),
            MenuItem("Invite team", OverlayState.pick, "Invite sent", icon="user-plus", disabled=True),
            MenuItem("Sign out", OverlayState.pick, "See you", icon="log-out", destructive=True),
        ],
    )
    yield Text(f"Last: {s.overlay.picked or 'none'}", muted=True, size="sm")


def dropdown_rich(s):
    yield DropdownMenu(
        "View",
        trigger_icon="layout-grid",
        items=[
            MenuLabel("Panel"),
            MenuCheck("Show grid", OverlayState.grid),
            MenuCheck("Show ruler", OverlayState.ruler, icon="ruler"),
            MenuSeparator(),
            MenuLabel("Layout"),
            MenuRadio(OverlayState.layout, [("list", "List"), ("cards", "Cards"), ("table", "Table")]),
            MenuSeparator(),
            MenuSub(
                "Share",
                [
                    MenuItem("Email", OverlayState.pick, "Email", icon="mail"),
                    MenuItem("Copy link", OverlayState.pick, "Link copied", icon="link"),
                    MenuSub("More", [MenuItem("Slack", OverlayState.pick, "Slack"), MenuItem("Teams", None)]),
                ],
                icon="share-2",
            ),
        ],
    )
    on = [name for name, flag in (("grid", s.overlay.grid), ("ruler", s.overlay.ruler)) if flag]
    yield Text(
        f"Showing: {', '.join(on) or 'nothing'} · layout {s.overlay.layout} · last: {s.overlay.picked or '-'}",
        muted=True,
        size="sm",
    )


def dropdown_icon(s):
    yield DropdownMenu(
        trigger_icon="ellipsis",
        items=[
            MenuItem("Rename", OverlayState.pick, "Rename", icon="pencil"),
            MenuItem("Duplicate", OverlayState.pick, "Duplicate", icon="copy"),
            MenuItem("Archive", OverlayState.pick, "Archive", icon="archive"),
        ],
    )


def dropdown_link(s):
    yield DropdownMenu(
        "Go to",
        items=[
            MenuItem("Button", to="button", icon="mouse-pointer-click"),
            MenuItem("Input", to="input", icon="text-cursor-input"),
        ],
    )


@docs("overlay", "DropdownMenu")
def dropdown_menu(s):
    yield page(
        "DropdownMenu",
        "A button that opens a menu of actions, with icons, shortcuts, labels, separators and disabled items.",
        demo(
            dropdown_basic,
            "Default",
            "The items are `MenuItem`; `MenuLabel` and `MenuSeparator` organize them. Arrows and Esc work. "
            "`key=` names the item (the Profile one is `item:profile`).",
        ),
        demo(
            dropdown_rich,
            "Submenu, check and single choice",
            "`MenuSub` opens another menu (→ opens, ← closes); `MenuCheck` checks and `MenuRadio` "
            "picks one, without closing. "
            "Typing a letter jumps to the next item that starts with it.",
        ),
        demo(dropdown_icon, "Icon only", "With no trigger text, it becomes the three-dot button."),
        demo(
            dropdown_link,
            "Going to another page",
            "The item handler calls `navigate`. With a plain `App(pages=...)`, `to=` does the same.",
        ),
        also=("MenuItem", "MenuLabel", "MenuSeparator", "MenuSub", "MenuCheck", "MenuRadio"),
        props={
            "trigger": "The trigger button text.",
            "items": "List of `MenuItem`, `MenuLabel`, `MenuSeparator`, `MenuSub`, `MenuCheck` and `MenuRadio`.",
            "trigger_icon": "Lucide icon of the trigger.",
        },
    )


# ---------------------------------------------------------------- ContextMenu


def context_basic(s):
    with ContextMenu(
        items=[
            MenuItem("Open", OverlayState.pick, "Open", icon="folder-open", shortcut="Enter"),
            MenuItem("Copy link", OverlayState.pick, "Link copied", icon="link"),
            MenuSub(
                "Open with",
                [
                    MenuItem("Editor", OverlayState.pick, "Editor"),
                    MenuItem("Browser", OverlayState.pick, "Browser"),
                ],
            ),
            MenuSeparator(),
            MenuItem("Delete", OverlayState.pick, "Deleted", icon="trash-2", destructive=True),
        ]
    ):
        yield Column(
            Text("Right-click here", muted=True, size="sm"),
            align="center",
            justify="center",
            css=CONTEXT_BOX,
        )
    yield Text(f"Chosen: {s.overlay.picked or 'none'}", muted=True, size="sm")


def context_toggle(s):
    mark = "Remove from favorites" if s.overlay.bookmarked else "Add to favorites"
    with ContextMenu(items=[MenuItem(mark, OverlayState.toggle_bookmark, icon="star")]):
        yield Row(
            Text("report-q4.pdf", weight="medium"),
            Badge("Favorite", tone="success") if s.overlay.bookmarked else None,
            gap=2,
            align="center",
            justify="center",
            css=CONTEXT_BOX,
        )


@docs("overlay", "ContextMenu")
def context_menu(s):
    yield page(
        "ContextMenu",
        "A right-click menu over any area. The items are the same as `DropdownMenu`.",
        demo(context_basic, "Default", width=24),
        demo(context_toggle, "Items that change with the state", "The items are recomputed on each render.", width=24),
        props={"items": "List of `MenuItem`, `MenuLabel` and `MenuSeparator`."},
    )


# ---------------------------------------------------------------- Menubar


def menubar_basic(s):
    yield Menubar(
        MenubarMenu(
            "File",
            [
                MenuItem("New", OverlayState.pick, "New file", icon="file-plus", shortcut="Ctrl+N"),
                MenuItem("Open...", OverlayState.pick, "Open file", icon="folder-open", shortcut="Ctrl+O"),
                MenuSeparator(),
                MenuItem("Quit", OverlayState.pick, "Quit", icon="log-out"),
            ],
        ),
        MenubarMenu(
            "Edit",
            [
                MenuItem("Undo", OverlayState.pick, "Undo", shortcut="Ctrl+Z"),
                MenuItem("Redo", OverlayState.pick, "Redo", shortcut="Ctrl+Shift+Z"),
            ],
        ),
        MenubarMenu(
            "View",
            [
                MenuCheck("Show grid", OverlayState.grid),
                MenuSub(
                    "Zoom",
                    [
                        MenuItem("Zoom in", OverlayState.pick, "Zoom in"),
                        MenuItem("Zoom out", OverlayState.pick, "Zoom out"),
                    ],
                ),
            ],
        ),
        MenubarMenu("Help", [MenuItem("Documentation", OverlayState.pick, "Documentation", icon="book-open")]),
    )
    yield Text(f"Last command: {s.overlay.picked or 'none'}", muted=True, size="sm")


@docs("overlay", "Menubar")
def menubar(s):
    yield page(
        "Menubar",
        "A menu bar in the window: a click opens, hovering switches menu and the arrows move between them.",
        demo(
            menubar_basic, "Default", "Each `MenubarMenu` has a label and the same items as `DropdownMenu`.", width=28
        ),
        also=("MenubarMenu",),
        props={
            "menus": "One or more `MenubarMenu`, as arguments.",
            "label": "Name of the bar for screen readers.",
        },
    )


# ---------------------------------------------------------------- CommandPalette


def palette_basic(s):
    with Row(gap=3, align="center"):
        yield Button("Open commands", icon="command", variant="outline", on_click=OverlayState.open_palette)
        yield Text(f"Last: {s.overlay.picked or 'none'}", muted=True, size="sm")
    yield CommandPalette(
        open=OverlayState.palette,
        placeholder="Type a command...",
        items=[
            MenuLabel("Project"),
            MenuItem("New file", OverlayState.pick, "New file", icon="file-plus"),
            MenuItem("Open folder", OverlayState.pick, "Open folder", icon="folder-open"),
            MenuLabel("Appearance"),
            MenuItem("Dark theme", OverlayState.pick, "Dark theme", icon="moon"),
            MenuItem("Light theme", OverlayState.pick, "Light theme", icon="sun"),
        ],
    )


def palette_query(s):
    with Row(gap=3, align="center"):
        yield Button("Find contact", icon="phone", variant="outline", on_click=OverlayState.open_palette_calls)
        yield Text(f"Typed: {s.overlay.typed or '-'} | Last: {s.overlay.picked or 'none'}", muted=True, size="sm")
    yield CommandPalette(
        open=OverlayState.palette_calls,
        placeholder="Name or number...",
        items=[MenuItem("Ann Smith", OverlayState.call, "Ann Smith", icon="user")],
        on_query=OverlayState.set_typed,
        on_submit=OverlayState.call,
        submit_label="Call {query}",
    )


@docs("overlay", "CommandPalette")
def command_palette(s):
    yield page(
        "CommandPalette",
        "A global command search: type to filter, arrows pick, Enter fires, Esc closes.",
        demo(
            palette_basic,
            "Default",
            "Also opens with `Ctrl+K`. Here, the shortcut opens the search of the showcase itself, "
            "which is a `CommandPalette`.",
        ),
        demo(
            palette_query,
            "Typed text",
            "`on_query` receives the text while typing; when no item matches, Enter calls `on_submit` with it.",
        ),
        props={
            "open": "A boolean state field: turns the search on and off.",
            "items": "List of `MenuItem`, `MenuLabel` and `MenuSeparator`.",
            "placeholder": "Text of the search field.",
            "on_change": "Handler called on open or close.",
            "on_query": "`on_query(state, text)`: what was typed, after a pause (empty on close). "
            "Up to 200 characters.",
            "on_submit": "`on_submit(state, text)`: Enter when no item matches; a row that uses the text appears.",
            "submit_label": 'Label of that row, with `{query}` in place of the text (default `Use "{query}"`).',
        },
    )
