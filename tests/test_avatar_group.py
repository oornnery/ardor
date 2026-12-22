"""AvatarGroup: what goes past `max` becomes a "+N" with a tooltip of the names."""

import pytest

from ardor import Avatar, AvatarGroup
from ardor.components.overlay import Tooltip

PEOPLE = [Avatar(name=n) for n in ("Ana Souza", "Bruno Lima", "Carla Dias", "Davi Rocha", "Eva Lins")]


def test_extra_avatars_become_a_counter_with_names():
    group = AvatarGroup(*PEOPLE, max=3)
    *shown, more = group.children
    assert shown == PEOPLE[:3]
    assert isinstance(more, Tooltip)
    assert more.props["text"] == "Davi Rocha, Eva Lins"
    assert more.children[0].props["initials"] == "+2"
    assert more.children[0].props["focusable"] is True  # Tab reaches the "+N" and opens the tooltip


def test_nothing_hidden_when_it_fits():
    assert AvatarGroup(*PEOPLE[:2], max=2).children == PEOPLE[:2]


def test_size_applies_to_all():
    group = AvatarGroup(Avatar(name="A"), Avatar(name="B"), size="lg")
    assert [c.props["size"] for c in group.children] == ["lg", "lg"]


@pytest.mark.parametrize("bad", [{"max": 0}, {"max": True}, {"max": "3"}, {"size": "xl"}])
def test_invalid_options_raise(bad):
    with pytest.raises(ValueError, match="Avatar"):
        AvatarGroup(Avatar(name="A"), **bad)


@pytest.mark.parametrize("bad", ["Ana"])
def test_only_avatars_allowed(bad):
    with pytest.raises(ValueError, match="Avatar"):
        AvatarGroup(bad)
