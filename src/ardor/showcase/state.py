"""The showcase state: the frame (sidebar, search, appearance) and one sub-state per group for the demos."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ardor import Look, State, copy, toast

from .kit import DemoUi, reset_look, set_app_mode
from .pages.actions import ActionsState
from .pages.blocks import BlocksState
from .pages.board import BoardState
from .pages.charts import ChartsState
from .pages.chat import ChatState
from .pages.chat_assistant import AssistantState
from .pages.chat_llm import LlmState
from .pages.choice import ChoiceState
from .pages.chrome import ChromeState
from .pages.content import ContentState
from .pages.custom import CustomState
from .pages.data import DataState
from .pages.diff import DiffState
from .pages.effects import EffectsState
from .pages.external import EmbedsState
from .pages.flow import FlowState
from .pages.graph import GraphState
from .pages.grid import GridState
from .pages.inputs import InputsState
from .pages.layout import LayoutState
from .pages.overlay import OverlayState
from .pages.timepicker import TimeState
from .pages.transfer import TransferState
from .pages.treetable import TreeTableState
from .pages.whiteboard import WhiteboardState
from .pages.windows import WindowsState

type Handler = Callable[..., Any]


class Showcase(State):
    collapsed: bool = False
    palette: bool = False
    themes_open: bool = False
    shortcuts_open: bool = False
    look: Look = Look(mode="light")
    ui: DemoUi = DemoUi()
    # one sub-state per demo group: when you write a new group, add its line here
    actions: ActionsState = ActionsState()
    inputs: InputsState = InputsState()
    choice: ChoiceState = ChoiceState()
    chat: ChatState = ChatState()
    llm: LlmState = LlmState()
    assistant: AssistantState = AssistantState()
    overlay: OverlayState = OverlayState()
    chrome: ChromeState = ChromeState()
    charts: ChartsState = ChartsState()
    embeds: EmbedsState = EmbedsState()
    effects: EffectsState = EffectsState()
    windows: WindowsState = WindowsState()
    custom: CustomState = CustomState()
    layout: LayoutState = LayoutState()
    content: ContentState = ContentState()
    data: DataState = DataState()
    diff: DiffState = DiffState()
    blocks: BlocksState = BlocksState()
    board: BoardState = BoardState()
    flow: FlowState = FlowState()
    graph: GraphState = GraphState()
    grid: GridState = GridState()
    transfer: TransferState = TransferState()
    timepicker: TimeState = TimeState()
    treetable: TreeTableState = TreeTableState()
    whiteboard: WhiteboardState = WhiteboardState()

    def toggle_sidebar(self) -> None:
        self.collapsed = not self.collapsed

    def toggle_theme(self) -> None:
        set_app_mode(self, "light" if self.look.mode == "dark" else "dark")

    def open_themes(self) -> None:
        self.themes_open = True

    def open_shortcuts(self) -> None:
        self.shortcuts_open = True

    def open_palette(self) -> None:
        self.palette = True

    def reset_look(self) -> None:
        reset_look(self)
        toast("Appearance restored")

    def copy_text(self, text: str) -> None:
        copy(text)
        toast("Copied", description=text)


@dataclass(frozen=True, slots=True)
class Binding:
    """An app shortcut: the key, what it does and (if the app handles it) the handler."""

    keys: str
    label: str
    group: str
    handler: Handler | None = None


BINDINGS = (
    Binding("Ctrl+K", "Search pages and actions", "General"),  # the CommandPalette opens by itself
    Binding("Ctrl+B", "Collapse or open the sidebar", "General", Showcase.toggle_sidebar),
    Binding("Ctrl+D", "Switch between light and dark theme", "General", Showcase.toggle_theme),
    Binding("Ctrl+,", "Open the themes", "General", Showcase.open_themes),
    Binding("Ctrl+/", "See the shortcuts", "General", Showcase.open_shortcuts),
    Binding("Alt+←", "Previous page", "Navigation", DemoUi.previous_page),
    Binding("Alt+→", "Next page", "Navigation", DemoUi.next_page),
    Binding("↑ ↓", "Move in the list", "Command palette"),
    Binding("Enter", "Open the chosen item", "Command palette"),
    Binding("Esc", "Close the palette, the panel or the dialog", "Command palette"),
    Binding("Tab", "Go to the next control", "Demos"),
    Binding("← →", "Switch tab (Preview and Code)", "Demos"),
)


def app_keys() -> dict[str, Handler]:
    names = {"←": "arrowleft", "→": "arrowright"}
    return {"+".join(names.get(part, part) for part in b.keys.split("+")): b.handler for b in BINDINGS if b.handler}
