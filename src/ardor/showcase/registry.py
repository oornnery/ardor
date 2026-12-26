"""The showcase registry: the groups, which components each one covers and the pages already written.

A page registers with `@docs("actions", "Button")` (see `components/page.py`). What has no page yet shows in the Home
cards as missing; the sidebar, the search (Ctrl+K) and previous/next only list what exists.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class Group:
    key: str
    title: str
    icon: str
    blurb: str
    names: tuple[str, ...]  # every component (or function) of the group, in sidebar order


GROUPS: dict[str, Group] = {
    g.key: g
    for g in (
        Group(
            "actions",
            "Actions",
            "mouse-pointer-click",
            "Buttons, toggles and links: what the user triggers.",
            ("Button", "ButtonGroup", "Toggle", "ToggleGroup", "Link", "Fab"),
        ),
        Group(
            "inputs",
            "Input",
            "text-cursor-input",
            "Text and number fields, checkboxes, selectors and forms.",
            (
                "Input",
                "KeyCapture",
                "TextArea",
                "Number",
                "InputGroup",
                "Checkbox",
                "RadioGroup",
                "Switch",
                "Select",
                "Slider",
                "Fieldset",
                "Form",
            ),
        ),
        Group(
            "choice",
            "Choice",
            "list-checks",
            "Search, dates, colors, tags and sortable lists.",
            (
                "Combobox",
                "Tags",
                "Calendar",
                "DatePicker",
                "TimePicker",
                "ColorPicker",
                "InputOTP",
                "Rating",
                "SortableList",
                "TransferList",
            ),
        ),
        Group(
            "layout",
            "Layout",
            "layout-panel-left",
            "Rows, columns, grids, bars, tabs and panels.",
            (
                "Row",
                "Column",
                "Grid",
                "Stack",
                "Center",
                "Spacer",
                "Page",
                "PageHeader",
                "AppShell",
                "Sidebar",
                "SidebarTrigger",
                "BottomNav",
                "NavItem",
                "Resizable",
                "SidePanel",
                "Fit",
                "Scroll",
                "Tabs",
                "Workspace",
                "Accordion",
                "Collapsible",
                "Separator",
                "Header",
                "StatusBar",
                "Toolbar",
                "Breadcrumb",
                "AspectRatio",
                "Carousel",
                "NavigationMenu",
            ),
        ),
        Group(
            "templates",
            "Templates",
            "layout-template",
            "Whole screens to start from: copy the code and change the content.",
            ("Dashboard", "Mail", "Settings screen", "Three panes", "Sign in", "Checkout", "Feed"),
        ),
        Group(
            "content",
            "Content",
            "file-text",
            "Text, cards, badges, alerts, progress and visual lists.",
            (
                "Text",
                "Heading",
                "Card",
                "Stat",
                "Badge",
                "Icon",
                "Avatar",
                "Image",
                "AudioPlayer",
                "QRCode",
                "Kbd",
                "Code",
                "Diff",
                "Markdown",
                "Empty",
                "Skeleton",
                "Alert",
                "Banner",
                "Progress",
                "Spinner",
                "Timeline",
                "Stepper",
                "Item",
                "DescriptionList",
                "RelativeTime",
            ),
        ),
        Group(
            "data",
            "Data",
            "table",
            "Tables, lists, pagination, logs and trees.",
            (
                "DataTable",
                "DataGrid",
                "DataView",
                "EventCalendar",
                "Table",
                "List",
                "Pagination",
                "Log",
                "Tree",
                "TreeTable",
            ),
        ),
        Group(
            "board",
            "Boards",
            "kanban",
            "Content reordered by dragging, a board of cards and a guided tour over the page.",
            ("Sortable", "Kanban", "Tour", "Whiteboard", "Gantt"),
        ),
        Group(
            "blocks",
            "Editor",
            "file-text",
            "Block text editor: headings, lists, tasks, quote, code and callout.",
            (
                "BlockEditor",
                "Outline",
                "Backlinks",
                "NoteHeader",
                "Properties",
                "EmojiPicker",
                "MarkdownEditor",
                "TagList",
                "SearchResults",
            ),
        ),
        Group(
            "flow",
            "Flow and graph",
            "git-branch",
            "A flow editor of nodes joined by wires, one of ordered steps, and an interactive graph of notes.",
            ("FlowEditor", "FlowSteps", "Graph"),
        ),
        Group(
            "chat",
            "Chat",
            "message-square",
            "Conversation, messages and the send field.",
            ("Chat", "ChatMessage", "ChatInput", "Assistant"),
        ),
        Group(
            "overlay",
            "Overlay",
            "layers",
            "Dialogs, panels, menus, hints and the command palette.",
            (
                "Dialog",
                "Sheet",
                "Drawer",
                "Popover",
                "Tooltip",
                "HoverCard",
                "DropdownMenu",
                "ContextMenu",
                "Menubar",
                "CommandPalette",
            ),
        ),
        Group(
            "chrome",
            "Chrome",
            "app-window",
            "App chrome parts: theme, search, shortcuts and appearance.",
            ("ThemeToggle", "SearchButton", "Shortcuts", "Appearance", "FileDrop", "FileUpload", "TitleBar", "Desktop"),
        ),
        Group(
            "charts",
            "Charts",
            "chart-column",
            "SVG generated in Python, with the theme colors.",
            ("Sparkline", "LineChart", "AreaChart", "BarChart", "PieChart", "RadialChart"),
        ),
        Group(
            "embeds",
            "External",
            "puzzle",
            "Components backed by an outside lib (optional extras).",
            ("Mermaid", "Map", "Terminal", "CodeEditor", "PdfView"),
        ),
        Group(
            "effects",
            "Effects",
            "zap",
            "Loose functions a handler calls: notices, dialogs, window, time.",
            (
                "toast",
                "confirm",
                "prompt",
                "choose",
                "alert",
                "background",
                "every",
                "cancel",
                "stop_every",
                "navigate",
                "current_page",
                "Outlet",
                "set_theme",
                "set_keys",
                "set_locale",
                "set_title",
                "window",
                "open_window",
                "copy",
                "focus",
                "scroll_to",
                "open_file",
                "save_file",
                "export_page",
                "pick_folder",
                "open_path",
                "open_url",
                "media_url",
                "quit_app",
                "lazy",
            ),
        ),
        Group(
            "custom",
            "Custom",
            "code",
            "The escape hatches: your HTML, your elements, your JS.",
            ("Html", "Element", "JsComponent", "raw"),
        ),
    )
}

# Parts that live on another component's page (the parent page shows them all).
COVERED: dict[str, str] = {
    "Span": "Grid", "CardAction": "Card", "CardFooter": "Card", "SidebarGroup": "Sidebar", "SidebarInset": "AppShell",
    "SidebarFooter": "Sidebar", "InputGroupAddon": "InputGroup", "ItemGroup": "Item",
    "MenuItem": "DropdownMenu", "MenuLabel": "DropdownMenu", "MenuSeparator": "DropdownMenu",
    "MenuSub": "DropdownMenu", "MenuCheck": "DropdownMenu", "MenuRadio": "DropdownMenu",
    "MenubarMenu": "Menubar", "NavGroup": "NavigationMenu", "NavLink": "NavigationMenu", "TableColumn": "Table",
    "TableState": "DataTable", "ChatThinking": "ChatMessage", "ChatTool": "ChatMessage",
    "ChatSuggestions": "Chat", "ChatSources": "ChatMessage", "ChatUsage": "ChatInput",
    "ChatToolOption": "ChatInput", "NavAction": "NavItem",
    "TreeItem": "Tree", "TreeMove": "Tree", "TreeRow": "TreeTable", "Marker": "Map", "Look": "Appearance",
    "close_window": "open_window", "window_open": "open_window",
    "AvatarGroup": "Avatar", "release_upload": "FileUpload",
    "DiffHunk": "Diff", "DiffLine": "Diff", "DiffComment": "Diff", "apply_hunks": "Diff",
    "ChartPick": "BarChart", "chart_svg": "BarChart", "export_chart": "BarChart",
    "terminal_write": "Terminal", "terminal_clear": "Terminal", "terminal_focus": "Terminal",
    "CodeDiagnostic": "CodeEditor", "CodeCursor": "CodeEditor", "CodePosition": "CodeEditor",
    "CodeCompletion": "CodeEditor", "CodeLocation": "CodeEditor", "code_goto": "CodeEditor",
    "code_select": "CodeEditor", "code_focus": "CodeEditor", "LanguageServer": "CodeEditor",
    "LanguageServers": "CodeEditor", "KnownServer": "CodeEditor", "installed_servers": "CodeEditor",
    "known_servers": "CodeEditor",
    "PdfSelection": "PdfView", "PdfSelectionPage": "PdfView", "PdfHighlight": "PdfView",
    "pdf_goto": "PdfView", "pdf_find": "PdfView",
    "cancellable": "cancel", "chat_append": "Assistant", "chat_append_end": "Assistant", "send": "JsComponent",
    "qr_matrix": "QRCode", "qr_svg": "QRCode", "wifi_qr": "QRCode",
    "reveal_path": "open_path", "focus_window": "window", "keep_open": "quit_app", "ScrollEvent": "Scroll",
    "unmask": "Input",
    "notify": "Desktop", "dismiss_notification": "Desktop", "Tray": "Desktop",
    "Locale": "set_locale", "format_number": "set_locale", "format_money": "set_locale",
    "format_percent": "set_locale", "format_date": "set_locale", "format_time": "set_locale",
    "format_datetime": "set_locale", "parse_number": "set_locale", "label_keys": "set_locale", "t": "set_locale",
    "FlowNode": "FlowEditor", "FlowEdge": "FlowEditor", "FlowChange": "FlowEditor", "auto_layout": "FlowEditor",
    "FlowStep": "FlowSteps", "SortMove": "Sortable",
    "GraphNode": "Graph",
    "GridColumn": "DataGrid", "GridEdit": "DataGrid",
    "DataField": "DataView", "DataFilter": "DataView", "DataQuery": "DataView", "ViewSpec": "DataView",
    "RowChange": "DataView", "formula_error": "DataView",
    "aggregate_records": "DataView", "Aggregation": "DataView", "Category": "DataView",
    "FilterGroup": "DataView", "Record": "DataView", "apply_query": "DataView", "read_records": "DataView",
    "group_records": "DataView", "rollup_values": "DataView", "evaluate_formula": "DataView",
    "records_to_csv": "DataView", "csv_to_records": "DataView", "filters_to_wire": "DataView",
    "filters_from_wire": "DataView",
    "CalendarEvent": "EventCalendar", "EventMove": "EventCalendar",
    "Block": "BlockEditor", "BlockChange": "BlockEditor", "BLOCK_FIELDS": "BlockEditor",
    "blocks_to_markdown": "BlockEditor", "markdown_to_blocks": "BlockEditor",
    "block_goto": "BlockEditor", "block_links": "BlockEditor", "block_outline": "BlockEditor",
    "markdown_escape": "Markdown", "markdown_outline": "Outline", "backlinks": "Backlinks", "link_graph": "Backlinks",
    "Property": "Properties", "count_tags": "TagList",
    "search_documents": "SearchResults", "search_snippets": "SearchResults", "text_stats": "StatusBar",
    "KanbanCard": "Kanban", "KanbanColumn": "Kanban", "KanbanMove": "Kanban", "TourStep": "Tour",
    "Shape": "Whiteboard", "BoardView": "Whiteboard", "whiteboard_goto": "Whiteboard", "snap_connectors": "Whiteboard",
    "GanttTask": "Gantt", "WorkspaceTab": "Workspace", "WorkspaceLayout": "Workspace", "WorkspacePane": "Workspace",
    "WorkspaceSplit": "Workspace",
    "open_doc": "Workspace", "close_doc": "Workspace", "split": "Workspace",
    "shapes_to_svg": "Whiteboard", "shapes_to_png": "Whiteboard", "shapes_to_pdf": "Whiteboard",
    "export_png": "Whiteboard",
    "shapes_to_canvas": "Whiteboard", "canvas_to_shapes": "Whiteboard", "canvas_losses": "Whiteboard",
}  # fmt: skip
# Public names that are not components (the lib base).
INFRA = frozenset(
    {"App", "Menu", "State", "Field", "FieldRef", "FrozenStateError", "Node"}
    | {
        "AlertTone",
        "AvatarSize",
        "ButtonVariant",
        "ChatRole",
        "Density",
        "Handler",
        "MenuEntry",
    }  # types to annotate with
    | {"ThemeMode", "ToastPosition", "Tone", "TrayEntry", "Prefs"}
)


# The pages that are not a component's: (title, icon).
FIXED: dict[str, tuple[str, str]] = {
    "home": ("Home", "house"),
    "settings": ("Settings", "settings"),
}


@dataclass(frozen=True, slots=True)
class Doc:
    slug: str
    name: str
    group: str
    view: Callable[[Any], Any]


DOCS: dict[str, Doc] = {}


def slugify(name: str) -> str:
    """`ButtonGroup` → `button-group`; `QRCode` → `qr-code`; `set_theme` → `set-theme`; `Sign in` → `sign-in`."""
    return re.sub(r"[_ ]|(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "-", name).lower()


def slug_of(name: str) -> str:
    """The slug of a page. A function (lowercase) that differs from a component only in case (`alert`, `Alert`)
    gets the `-effect` suffix: `alert-effect`."""
    slug = slugify(name)
    taken = any(n != name and slugify(n) == slug for g in GROUPS.values() for n in g.names)
    return f"{slug}-effect" if taken and name.islower() else slug


def docs(group: str, name: str) -> Callable[[Callable[[Any], Any]], Callable[[Any], Any]]:
    """Registers the view as the page of component `name`, in group `group`."""
    if name not in GROUPS[group].names:
        raise ValueError(f"{name!r} is not in the list of group {group!r} (registry.py)")

    def register(view: Callable[[Any], Any]) -> Callable[[Any], Any]:
        doc = Doc(slug_of(name), name, group, view)
        if doc.slug in DOCS:
            raise ValueError(f"page {name!r} is already registered")
        DOCS[doc.slug] = doc
        return view

    return register


def ordered(group: str | None = None) -> list[Doc]:
    """The registered pages, in the order of the groups and of each one's name list."""
    by_name = {d.name: d for d in DOCS.values()}
    keys = [group] if group else list(GROUPS)
    return [by_name[n] for k in keys for n in GROUPS[k].names if n in by_name]


def neighbours(slug: str) -> tuple[Doc | None, Doc | None]:
    """(previous, next) of a component page, in sidebar order."""
    seq = ordered()
    index = next((i for i, d in enumerate(seq) if d.slug == slug), None)
    if index is None:
        return None, None
    return (seq[index - 1] if index else None), (seq[index + 1] if index + 1 < len(seq) else None)


def all_slugs() -> list[str]:
    """All pages in Alt+←/→ walking order: home, the components and, last, settings."""
    first, *rest = FIXED
    return [first, *(d.slug for d in ordered()), *rest]
