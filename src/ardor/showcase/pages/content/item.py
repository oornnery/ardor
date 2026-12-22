"""The Item page."""

from __future__ import annotations

from ardor import Avatar, Button, Column, Item, ItemGroup, Separator, Text

from ...components import demo, page
from ...data.media import AVATAR, AVATAR_GREEN, AVATAR_WARM
from ...registry import docs
from .state import ContentState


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
        yield Item(title="Flush", description="No side padding.", icon="file", variant="flush")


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


def item_inset():
    with Column(gap=2, width="100%"):
        yield Item(title="With an icon", description="Its text starts after the icon.", icon="file", variant="outline")
        yield Item(
            title="Inset",
            description="`inset=True` lines the text up with the row above.",
            variant="outline",
            inset=True,
        )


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
        demo(
            item_inset,
            "Inset",
            "`inset=True` pads a row without an icon so its text lines up with one that has it.",
            width=30,
        ),
        props={
            "title": "The first line, highlighted.",
            "description": "The supporting line.",
            "icon": "Lucide icon in a bordered square.",
            "media": "A component (an `Avatar`, an `Image`) instead of the icon.",
            "actions": "List of components aligned to the right.",
            "variant": "`default`, `outline`, `muted` or `flush` (no side padding or radius, to fill a panel).",
            "size": "`default` or `sm`.",
            "inset": "Pads the row on the left by the width of an icon, to line up with rows that have one.",
            "on_click": "Makes the item clickable (Enter and Space too).",
            "value": "What the handler receives.",
        },
        also=("ItemGroup",),
    )
