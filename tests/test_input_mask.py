"""Input(mask=): atalhos, validação do texto que cabe na máscara e `unmask`."""

import pytest

from ardor import App, Field, Input, State, unmask
from ardor.testing import Tester


class S(State):
    cpf: Field = Field()
    plate: Field = Field()


def view(s: S):
    yield Input(s.cpf, key="cpf", mask="cpf", clearable=True, max_length=14, debounce=200)
    yield Input(s.plate, key="plate", mask="AAA-0*00")


def fresh() -> Tester[S]:
    return Tester(App(S(), view))


def test_shortcuts_expand_to_the_pattern_the_page_receives():
    for name, pattern in {
        "cpf": "000.000.000-00",
        "cnpj": "00.000.000/0000-00",
        "phone": "(00) 00000-0000",
        "cep": "00000-000",
        "date": "00/00/0000",
    }.items():
        assert Input("", mask=name).props["mask"] == pattern
    assert Input("", mask="00:00").props["mask"] == "00:00"
    assert "mask" not in Input("").props


def test_masked_text_is_stored_even_when_incomplete():
    t = fresh()
    t.change("cpf", "123.4")
    assert t.state.cpf.value == "123.4"
    t.change("cpf", "123.456.789-00")
    assert t.state.cpf.value == "123.456.789-00"


@pytest.mark.parametrize("text", ["123456", "123.456.789-000", "12a", "123,4"])
def test_text_outside_the_mask_is_rejected(text):
    t = fresh()
    t.change("cpf", text)
    assert t.state.cpf.value == ""


def test_letter_and_any_tokens():
    t = fresh()
    t.change("plate", "ABC-1D23")
    assert t.state.plate.value == "ABC-1D23"
    t.change("plate", "AB1")
    assert t.state.plate.value == "ABC-1D23"


def test_initial_value_is_put_in_the_mask():
    assert Input("12345678900", mask="cpf").props["value"] == "123.456.789-00"  # guardado sem pontuação
    assert Input("123.456", mask="cpf").props["value"] == "123.456"
    assert Input("1234", mask="cpf").props["value"] == "123.4"
    assert Input("abc", mask="cpf").props["value"] == ""


def test_other_props_still_reach_the_page():
    props = fresh().find("cpf").props
    assert props["clearable"] is True
    assert props["max_length"] == 14
    assert props["debounce"] == 200


def test_unmask_keeps_letters_and_digits_only():
    assert unmask("123.456.789-00") == "12345678900"
    assert unmask("(11) 99999-0000") == "11999990000"
    assert unmask("ABC-1D23") == "ABC1D23"
