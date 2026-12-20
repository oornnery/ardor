"""A list row with the person's avatar: used by the activity feed, the customer list and the sidebar footer."""

from __future__ import annotations

from typing import Any

from ardor import Avatar, Item


def person_item(name: str, description: str, **options: Any) -> Item:
    """An `Item` titled with `name` and an avatar for it; `options` go to `Item` (size, actions, key ...)."""
    return Item(title=name, description=description, media=Avatar(name=name), **options)
