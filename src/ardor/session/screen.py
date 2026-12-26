"""What the session talks to: the transport of a window, and each open window (`Screen`)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

from .. import desktop
from ..tree import Callback, Node

if TYPE_CHECKING:
    from .session import Session


class Transport(Protocol):
    native: bool  # system window: `frameless` only works with it

    def send(self, message: dict[str, Any]) -> None: ...
    def window(self, action: str, arg: Any) -> None: ...
    def file_dialog(self, kind: str, options: dict[str, Any]) -> Any: ...
    def open_window(self, session: Session, name: str, options: dict[str, Any]) -> Transport: ...
    def close(self) -> None: ...
    def open_path(self, path: str, *, reveal: bool) -> None: ...
    def open_url(self, url: str) -> None: ...
    def export_page(self, path: str) -> None: ...
    def media_url(self, path: Path) -> str: ...
    def notify(self, session: Session, note: desktop.Notice, on_click: Callable[..., Any] | None) -> None: ...
    def dismiss_notice(self, session: Session, key: str) -> None: ...
    def set_tray(self, session: Session, tray: desktop.Tray, items: tuple[desktop.TrayEntry, ...]) -> None: ...


@runtime_checkable
class RowSource(Protocol):
    """A data node that hands its rows in slices while the page scrolls (`rows`)."""

    def slice_rows(self, start: int, end: int) -> dict[str, Any]: ...


@dataclass(eq=False)
class Screen:
    """An open window: its view, its transport and what was mounted in it (the state is the session's)."""

    name: str
    view: Callable[..., Any]
    transport: Transport
    title: str
    frameless: bool = False
    tree: Node | None = None
    handlers: dict[int | str, dict[str, Callback]] = field(default_factory=dict)
    data_nodes: dict[int, Node] = field(default_factory=dict)
    echo_nodes: dict[int, Node] = field(default_factory=dict)  # nodes with an `echo` event, by id
    turns: dict[int, object] = field(default_factory=dict)  # the last event of each of them still running
    lazy_cache: dict[Any, Node] = field(default_factory=dict)
    tables: dict[int, tuple[Any, int]] = field(default_factory=dict)  # tree.TableRows by id
    rows_kept: list[Any] = field(default_factory=list)
