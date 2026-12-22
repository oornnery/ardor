"""The type aliases a user annotates with can be imported from `ardor`."""

import typing

import ardor
from ardor import Tone

TYPES = ["AlertTone", "AvatarSize", "ButtonVariant", "ChatRole", "Density", "Handler", "MenuEntry"]
TYPES += ["ThemeMode", "ToastPosition", "Tone", "TrayEntry", "Prefs"]


def test_a_badge_function_can_be_annotated_with_tone():
    def tone(value: int) -> Tone:
        return "success" if value else "destructive"

    assert tone(1) in typing.get_args(Tone.__value__)


def test_the_type_aliases_are_public():
    assert all(name in ardor.__all__ and hasattr(ardor, name) for name in TYPES)
