"""Building each window's view, comparing it with the mounted tree, pages, and several windows."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Any

from .. import media
from ..components.content import Alert
from ..effects.effects import BACK, FORWARD, MAIN, Effects, Frame, _frame, _route
from ..tree import Node, build, diff, iter_nodes
from .screen import Screen, Transport

if TYPE_CHECKING:
    from .session import Session


class Render:
    """The `Session` part that builds and compares views."""

    def _effects(self: Session, window: str | None = None) -> Effects:
        window = window or self.origin
        screen = self.screens.get(window)
        return Effects(
            pages=tuple(self.app.pages),
            page=self.page,
            window=window,
            windows=frozenset(self.screens),
            media=self.media_url,
            uploads=getattr(self.transport, "uploads", None),
            tree=screen.tree if screen else None,
        )

    def media_url(self: Session, path: str | os.PathLike[str]) -> str:
        """The URL the page uses for a file in `App(media=...)`; `ValueError` for any other."""
        return self.transport.media_url(media.resolve(path, self.app.media))

    def _build(self: Session, screen: Screen) -> tuple[Node, Any]:
        route = _route.set((self.page, self.app.pages[self.page]) if self.page is not None else None)
        frame = _frame.set(Frame(screen.name, screen.title, screen.frameless, frozenset(self.screens), self.media_url))
        try:
            return build(screen.view, self.state, screen.lazy_cache, screen.tables)
        finally:
            _frame.reset(frame)
            _route.reset(route)

    def go(self: Session, page: str | int) -> None:
        """Switch page (`navigate`): remember the previous one for `-1` and send only what changed on screen."""
        if page in (BACK, FORWARD):
            source, sink = (self.history, self.undone) if page == BACK else (self.undone, self.history)
            if not source:
                return
            target = source.pop()
            if self.page is not None:
                sink.append(self.page)
        elif page == self.page:
            return
        else:
            target = str(page)
            if target not in self.app.pages:
                raise ValueError(f"navigate({page!r}): unknown page ({', '.join(self.app.pages)})")
            if self.page is not None:
                self.history.append(self.page)
            self.undone.clear()
        self.page = target
        self._refresh()

    def _render_tree(self: Session, screen: Screen, *, first: bool = False) -> Node | None:
        try:
            tree, builder = self._build(screen)
        except Exception as exc:
            self._report(exc)  # the previous screen stays
            if not first:
                return None
            # first mount: there is no previous screen, and a toast alone would leave the window white
            tree = Alert(text=self._error_text(exc), tone="destructive", icon="circle-alert", pad=4)
            self._assign_all(tree)
            self._index(screen, tree)
            return tree
        screen.lazy_cache, screen.tables, screen.rows_kept = builder.lazy_next, builder.tables_next, builder.rows_kept
        if screen.tree is None:
            self._assign_all(tree)
        self._index(screen, tree)
        return tree

    def _assign_all(self: Session, tree: Node) -> None:
        for node in iter_nodes(tree):
            node.id = next(self.ids)

    def _rerender(self: Session, screen: Screen) -> list[list[Any]]:
        old = screen.tree
        try:
            tree, builder = self._build(screen)
        except Exception as exc:
            self._report(exc)
            return []
        patches: list[list[Any]] = []
        if old is None:
            self._assign_all(tree)
        else:
            diff(old, tree, self.ids, patches)
        screen.lazy_cache, screen.tables, screen.rows_kept = builder.lazy_next, builder.tables_next, builder.rows_kept
        screen.tree = tree
        self._index(screen, tree)
        return patches

    def _index(self: Session, screen: Screen, tree: Node) -> None:
        screen.handlers = {k: v for k, v in screen.handlers.items() if isinstance(k, str)}  # dialogs stay
        screen.data_nodes, screen.echo_nodes = {}, {}
        for node in iter_nodes(tree):
            if node.events:
                screen.handlers[node.id] = node.events
                if any(callback.echo for callback in node.events.values()):
                    screen.echo_nodes[node.id] = node
            if node.data is not None:
                screen.data_nodes[node.id] = node

    # ------------------------------------------------------------ several windows

    def open_window(self: Session, name: str, title: str, size: tuple[int, int], frameless: bool) -> None:
        """`open_window`: create the window through the transport; it mounts when its page calls `ready`."""
        if name in self.screens:
            self.screens[name].transport.window("focus", None)
            return
        view = self.app.windows.get(name)
        if view is None:
            known = ", ".join(self.app.windows) or "the app has no windows="
            raise ValueError(f"open_window({name!r}): unknown window ({known})")
        options = {"title": title, "size": size, "frameless": frameless, "theme": self.theme}
        transport = self.transport.open_window(self, name, options)
        self.screens[name] = Screen(name, view, transport, title, frameless and transport.native)
        self._refresh()  # `window_open(name)` changed in the other windows

    def close_window(self: Session, name: str) -> None:
        """`close_window`: closing the main window closes the app (and the other windows with it)."""
        if name == MAIN:
            self.quit()
            return
        screen = self.screens.get(name)
        if screen is not None:
            screen.transport.close()
            self._forget_window(name, screen.transport)

    def close_windows(self: Session) -> None:
        """Close the extra windows (the main one closed). Called by the transport, from any thread."""
        self.submit(self._close_extras)

    def _close_extras(self: Session) -> None:
        for name in [n for n in self.screens if n != MAIN]:
            self.close_window(name)

    def _forget_window(self: Session, name: str, transport: Transport) -> None:
        if name != MAIN and name in self.screens and self.screens[name].transport is transport:
            del self.screens[name]
            self._refresh()
