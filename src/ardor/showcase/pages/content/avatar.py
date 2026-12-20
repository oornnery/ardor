"""The Avatar page."""

from __future__ import annotations

from ardor import Avatar, AvatarGroup, Column, Row, Slider

from ...components import demo, page
from ...data.media import AVATAR, AVATAR_GREEN, AVATAR_WARM
from ...registry import docs
from .state import ContentState


def avatar_basic():
    with Row(gap=3):
        yield Avatar(name="Ann Smith")
        yield Avatar(name="Ben")
        yield Avatar(name="Cara Dunn Lee")
        yield Avatar()


def avatar_photo():
    with Row(gap=3):
        yield Avatar(src=AVATAR, name="Ann Smith")
        yield Avatar(src=AVATAR_WARM, name="Ben Lee")
        yield Avatar(src=AVATAR_GREEN, name="Cara Dunn")


def avatar_group(s):
    team = (
        Avatar(src=AVATAR, name="Ann Smith"),
        Avatar(src=AVATAR_WARM, name="Ben Lee"),
        Avatar(src=AVATAR_GREEN, name="Cara Dunn"),
        Avatar(name="Dave Rock"),
        Avatar(name="Eve Lin"),
        Avatar(name="Cal Moore"),
    )
    with Column(gap=3):
        yield Slider(ContentState.group_max, min=1, max=6, label=f"max: {s.content.group_max}")
        yield AvatarGroup(*team, max=s.content.group_max)
        yield AvatarGroup(*team[:3], size="lg")


def avatar_broken():
    with Row(gap=3):
        yield Avatar(src="/missing.png", name="Ann Smith")


def avatar_sizes():
    with Row(gap=3, align="center"):
        yield Avatar(name="Ann Smith", size="sm")
        yield Avatar(name="Ann Smith")
        yield Avatar(name="Ann Smith", size="lg")
        yield Avatar(name="Ann Smith", size=16)
        yield Avatar(src=AVATAR, name="Ann Smith", size=20)


@docs("content", "Avatar")
def avatar_page(s):
    yield page(
        "Avatar",
        "A person's photo, or the initials of the name when there is no photo.",
        demo(avatar_basic, "Initials", "The initials come from `name`: first and last word; with no name, `?`."),
        demo(avatar_photo, "With a photo", "`src` accepts a path, URL or `data:`."),
        demo(
            avatar_group,
            "In a group",
            "`AvatarGroup` overlaps the avatars; what goes past `max` becomes `+N`, with the names in a hint.",
        ),
        demo(avatar_broken, "A photo that fails", "If the image does not load, the initials show."),
        demo(
            avatar_sizes,
            "Sizes",
            "`size`: `sm`, `md` (default), `lg` or a scale number (16 = 4rem). Initials and photo follow.",
        ),
        props={
            "src": "The photo: path, URL or `data:`.",
            "trusted": "True: accepts `src` on localhost or an internal network (your own address, not external data).",
            "name": "The name; becomes the initials when there is no `src`.",
            "size": "`sm`, `md` (default), `lg` or a scale number (4 = 1rem).",
            "AvatarGroup(max=)": "How many avatars show (4); the rest becomes `+N` with a hint of the names.",
            "AvatarGroup(size=)": "The size of all avatars in the group, as in `Avatar`.",
        },
    )
