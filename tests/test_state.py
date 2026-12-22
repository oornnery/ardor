"""Frozen state, per-event draft and paths inside the state."""

from typing import TYPE_CHECKING

import pytest

from ardor import Field, FieldRef, FrozenStateError, State
from ardor.state import find_path, read_path, write_path

if TYPE_CHECKING:
    from decimal import Decimal


class Host(State):
    name: str = ""
    up: bool = True


class Dash(State):
    hosts: tuple[Host, ...] = ()
    selected: Host = Host()
    name: Field = Field()
    dark: bool = False


def test_state_is_frozen_outside_handlers():
    s = Dash()
    with pytest.raises(FrozenStateError):
        s.dark = True


def test_set_returns_a_changed_copy():
    s = Dash()
    t = s.set(dark=True)
    assert (s.dark, t.dark) == (False, True)
    assert t.is_frozen


def test_draft_is_mutable_and_freeze_freezes_nested():
    draft = Dash().draft()
    draft.dark = True
    draft.selected.name = "srv"  # reading a nested State in the draft returns a draft of it
    frozen = draft.freeze()
    assert frozen.selected.name == "srv"
    with pytest.raises(FrozenStateError):
        frozen.selected.name = "x"


def test_class_attribute_is_a_field_ref():
    assert isinstance(Dash.dark, FieldRef)
    assert find_path(Dash(), Dash.dark) == ("dark",)


def test_each_instance_gets_its_own_default_field():
    assert Dash().name is not Dash().name


def test_find_path_by_identity_inside_tuples():
    host = Host("b")
    s = Dash(hosts=(Host("a"), host))
    path = find_path(s, host)
    assert path == ("hosts", 1)
    assert read_path(s, path) is host


def test_write_path_rebuilds_tuples_below_the_root_draft():
    s = Dash(hosts=(Host("a"), Host("b")))
    draft = s.draft()
    write_path(draft, ("hosts", 1, "up"), False)
    assert draft.freeze().hosts[1].up is False
    assert s.hosts[1].up is True  # the original does not change


def test_field_named_like_a_state_method_is_refused():
    with pytest.raises(TypeError, match="draft"):  # built at run time: the checker already refuses it written out
        type("Bad", (State,), {"__annotations__": {"draft": str}, "draft": ""})


def test_a_field_typed_with_a_name_that_exists_only_for_the_type_checker_is_accepted():
    class Lazy(State):
        later: Decimal | None = None

    assert Lazy().later is None
