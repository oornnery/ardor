"""The showcase state: the frame (sidebar, search, appearance) and one sub-state per group for the demos.

A group contributes its sub-states from `pages/<group>/state.py`; add one line here for each.
"""

from __future__ import annotations

from dataclasses import replace

from ardor import Look, State, copy, navigate, quit_app, toast

from .components import DemoUi, RegionUi, reset_look, set_app_mode
from .pages.actions.state import ActionsState
from .pages.blocks.md.state import MarkdownState
from .pages.blocks.note.state import NoteState
from .pages.blocks.state import BlocksState
from .pages.board.state import BoardState, GanttState, SortState, WhiteboardState
from .pages.charts.state import ChartsState
from .pages.chat.state import AssistantState, ChatState, LlmState
from .pages.choice.state import ChoiceState, TimeState
from .pages.chrome.state import ChromeState
from .pages.content.state import ContentState, DiffState
from .pages.custom.state import CustomState
from .pages.data.state import DatabaseState, DataState, GridState, TreeTableState
from .pages.effects.state import EffectsState, WindowsState
from .pages.embeds.pdf_state import PdfState
from .pages.embeds.state import EmbedsState
from .pages.flow.state import FlowState, GraphState, StepsState
from .pages.inputs.state import InputsState
from .pages.layout.state import LayoutState, WorkspaceState
from .pages.overlay.state import OverlayState
from .pages.templates.state import (
    CheckoutState,
    DashboardState,
    FeedState,
    MailState,
    PanesState,
    SettingsState,
    SignInState,
)

COMPACT_SCALE = 90  # percent: the View > Compact menu


class Showcase(State):
    collapsed: bool = False
    palette: bool = False
    themes_open: bool = False
    shortcuts_open: bool = False
    about_open: bool = False
    look: Look = Look(mode="light")
    ui: DemoUi = DemoUi()
    region: RegionUi = RegionUi()
    # one sub-state per demo group: when you write a new group, add its line here
    actions: ActionsState = ActionsState()
    inputs: InputsState = InputsState()
    choice: ChoiceState = ChoiceState()
    timepicker: TimeState = TimeState()
    chat: ChatState = ChatState()
    llm: LlmState = LlmState()
    assistant: AssistantState = AssistantState()
    overlay: OverlayState = OverlayState()
    chrome: ChromeState = ChromeState()
    charts: ChartsState = ChartsState()
    embeds: EmbedsState = EmbedsState()
    pdf: PdfState = PdfState()
    effects: EffectsState = EffectsState()
    windows: WindowsState = WindowsState()
    custom: CustomState = CustomState()
    layout: LayoutState = LayoutState()
    content: ContentState = ContentState()
    diff: DiffState = DiffState()
    data: DataState = DataState()
    grid: GridState = GridState()
    database: DatabaseState = DatabaseState()
    treetable: TreeTableState = TreeTableState()
    blocks: BlocksState = BlocksState()
    markdown: MarkdownState = MarkdownState()
    note: NoteState = NoteState()
    board: BoardState = BoardState()
    sort: SortState = SortState()
    whiteboard: WhiteboardState = WhiteboardState()
    gantt: GanttState = GanttState()
    workspace: WorkspaceState = WorkspaceState()
    flow: FlowState = FlowState()
    steps: StepsState = StepsState()
    graph: GraphState = GraphState()
    dashboard: DashboardState = DashboardState()
    mail: MailState = MailState()
    settings: SettingsState = SettingsState()
    panes: PanesState = PanesState()
    access: SignInState = SignInState()
    checkout: CheckoutState = CheckoutState()
    feed: FeedState = FeedState()

    def toggle_sidebar(self) -> None:
        self.collapsed = not self.collapsed

    def go_back(self) -> None:
        navigate(-1)

    def go_forward(self) -> None:
        navigate(1)

    def toggle_theme(self) -> None:
        set_app_mode(self, "light" if self.look.mode == "dark" else "dark")

    def open_themes(self) -> None:
        self.themes_open = True

    def open_shortcuts(self) -> None:
        self.shortcuts_open = True

    def open_about(self) -> None:
        self.about_open = True

    def set_compact(self, on: bool) -> None:
        self.look = replace(self.look, scale=COMPACT_SCALE if on else 100)

    def quit(self) -> None:
        quit_app()

    def open_palette(self) -> None:
        self.palette = True

    def reset_look(self) -> None:
        reset_look(self)
        toast("Appearance restored")

    def copy_text(self, text: str) -> None:
        copy(text)
        toast("Copied", description=text)
