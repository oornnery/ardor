"""The label catalogue: overrides, plurals, the pt-BR translation, and that JS and the catalogue agree."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from ardor import App, Locale, State, label_keys, t
from ardor.l10n import L10n, using
from ardor.labels.labels import CATALOGUE, check_keys, plain
from ardor.labels.pt import PT

ROOT = Path(__file__).resolve().parent.parent
KINDS = ROOT / "frontend" / "src"
HOLE = re.compile(r"\{(\w+)\}")
JS_KEY = re.compile(r"""UI\.t\(\s*["`]([\w.]+)["`]""")
PY_KEY = re.compile(r"""\b(?:t\(\s*|pick\([^,()]+(?:\([^()]*\))?,\s*)["']([\w.]+)["']""")
KEY_STRING = re.compile(r"""["']([a-z][a-z_]*(?:\.[a-z_0-9]+)+)["']""")

GROUPS = {key.split(".")[0] for key in CATALOGUE}


def holes(label) -> set[str]:
    texts = [label] if isinstance(label, str) else list(label.values())
    return {h for text in texts for h in HOLE.findall(text)}


def test_catalogue_entries_are_text_or_one_other_pairs():
    for key, label in CATALOGUE.items():
        assert re.fullmatch(r"[a-z_]+(\.[a-z_0-9]+)+", key), key
        assert isinstance(label, str) or set(label) == {"one", "other"}, key


def test_pt_br_has_exactly_the_keys_and_placeholders_of_english():
    assert set(PT) == set(CATALOGUE)
    for key, label in CATALOGUE.items():
        assert holes(PT[key]) == holes(label), key
        assert isinstance(PT[key], str) == isinstance(label, str), key


def test_language_pt_picks_the_translation_and_app_labels_win():
    en = L10n.build("en-US")
    pt = L10n.build("pt-BR", {"common.cancel": "Voltar"})
    assert en.labels["common.cancel"] == "Cancel"
    assert pt.labels["common.cancel"] == "Voltar"
    assert pt.labels["common.close"] == PT["common.close"]


def test_unknown_label_keys_raise_with_the_nearest_names():
    with pytest.raises(ValueError, match=r"common\.cancel"):
        check_keys({"common.cancle": "x"})
    with pytest.raises(ValueError, match="unknown label keys"):
        App(State(), lambda s: None, labels={"nope.nothing": "x"})


def test_t_reads_the_active_app_and_fills_holes_and_plurals():
    with using(L10n.build("en")):
        assert t("grid.delete_rows", count=1) == "Delete row"
        assert t("grid.delete_rows", count=3) == "Delete 3 rows"
        assert t("table.select_row", n=4) == "Select row 4"
    with using(L10n.build("pt")):  # Portuguese and French count 0 as "one"
        assert plain(PT["grid.delete_rows"], {"count": 0}, zero_is_one=True) == "Excluir linha"
        assert t("grid.delete_rows", count=2) == "Excluir 2 linhas"
    with using(L10n.build(Locale("fr"))):
        assert plain({"one": "a", "other": "b"}, {"count": 0}, zero_is_one=True) == "a"


def test_label_keys_is_the_catalogue():
    assert label_keys() == CATALOGUE


def _js_files():
    return list(KINDS.rglob("*.js"))


def _py_files():
    return [p for p in (ROOT / "src" / "ardor").rglob("*.py") if "showcase" not in p.parts and "labels" not in p.parts]


def _comment_free(text: str) -> str:
    return re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)


def used_keys() -> set[str]:
    keys: set[str] = set()
    for path in _js_files():
        text = _comment_free(path.read_text(encoding="utf-8"))
        keys |= set(JS_KEY.findall(text))
        keys |= {k for k in KEY_STRING.findall(text) if k in CATALOGUE}  # keys held in tables, read by UI.t later
    for path in _py_files():
        text = path.read_text(encoding="utf-8")
        keys |= set(PY_KEY.findall(text)) | {k for k in KEY_STRING.findall(text) if k in CATALOGUE}
    return keys


def test_every_key_the_code_uses_is_in_the_catalogue():
    called = set()
    for path in _js_files():
        text = _comment_free(path.read_text(encoding="utf-8"))
        called |= set(JS_KEY.findall(text))
        called |= {k for k in KEY_STRING.findall(text) if k.split(".")[0] in GROUPS}  # keys in label tables
    for path in _py_files():
        called |= set(PY_KEY.findall(path.read_text(encoding="utf-8")))
    assert sorted(called - set(CATALOGUE)) == []


def test_every_catalogue_key_is_used_somewhere():
    assert sorted(set(CATALOGUE) - used_keys()) == []
