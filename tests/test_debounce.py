"""`debounce=` of Input and TextArea: goes to the renderer only when greater than 0."""

import pytest

from ardor import Input, TextArea


@pytest.mark.parametrize("cls", [Input, TextArea])
def test_debounce_goes_to_props_only_when_set(cls) -> None:
    assert cls("", debounce=300).to_json()["p"]["debounce"] == 300
    assert "debounce" not in cls("").to_json()["p"]


def test_rejects_negative_debounce() -> None:
    with pytest.raises(ValueError, match="debounce"):
        Input("", debounce=-1)
