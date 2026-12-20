"""The overlay group state: what its demos change."""

from __future__ import annotations

from ardor import Field, State, toast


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
