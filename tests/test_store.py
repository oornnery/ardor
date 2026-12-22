"""`App(store=)`: preferences in the user's config folder. Tests only touch `tmp_path`."""

from __future__ import annotations

import json
import logging

import pytest

from ardor import App, Button, State, set_locale, set_theme
from ardor.store import DATA_MAX_BYTES, MAX_BYTES, Prefs
from ardor.testing import Tester


@pytest.fixture(autouse=True)
def config(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setattr("ardor.store.sys.platform", "linux")
    return tmp_path / "lab" / "prefs.json"


class Lab(State):
    def dark(self) -> None:
        set_theme("dark")


def view(s):
    yield Button("dark", on_click=Lab.dark, key="dark")


def test_nothing_is_written_without_a_store(config):
    app = App(Lab(), view)
    app.prefs.set("a", 1)
    t = Tester(app)
    t.click("dark")
    assert app.prefs.get("a") == 1
    assert not config.parent.exists()
    t.close()


def test_prefs_are_saved_and_loaded_by_the_next_run(config):
    App(Lab(), view, store="lab").prefs.set("sidebar", {"open": False})
    assert json.loads(config.read_text())["prefs"] == {"sidebar": {"open": False}}
    assert App(Lab(), view, store="lab").prefs.get("sidebar") == {"open": False}
    assert App(Lab(), view, store="lab").prefs.get("missing", 7) == 7


def test_the_theme_the_user_chose_wins_at_the_next_start(config):
    t = Tester(App(Lab(), view, store="lab", theme="light"))
    t.click("dark")
    t.close()
    assert App(Lab(), view, store="lab", theme="light").theme == "dark"
    assert App(Lab(), view, theme="light").theme == "light"


def test_set_never_leaves_a_temp_file_behind(config):
    App(Lab(), view, store="lab").prefs.set("a", 1)
    assert [p.name for p in config.parent.iterdir()] == ["prefs.json"]


@pytest.mark.parametrize("bad", [object(), float("nan")])
def test_set_refuses_a_value_that_is_not_json(bad):
    prefs = Prefs()
    prefs.set("ok", 1)
    with pytest.raises(ValueError, match="JSON"):
        prefs.set("bad", bad)
    assert prefs.get("bad") is None


@pytest.mark.parametrize("bad", [1])
def test_set_refuses_a_key_that_is_not_text(bad):
    with pytest.raises(ValueError, match="key"):
        Prefs().set(bad, "a")


def test_set_refuses_what_would_pass_the_size_cap(config):
    prefs = Prefs("lab")
    with pytest.raises(ValueError, match="too big"):
        prefs.set("big", "x" * MAX_BYTES)
    assert not config.exists()


@pytest.mark.parametrize(
    "bad", ["", ".", "..", "a/b", "a\\b", ".hidden", "x.", " x", "a" * 80, "a\x00b", "CON", "nul.x", "com1"]
)
def test_store_name_must_be_a_plain_name(bad):
    with pytest.raises(ValueError, match="plain name"):
        Prefs(bad)


@pytest.mark.parametrize(
    "text",
    ["{broken", "[1, 2]", '"text"', "\xff\xfe"],
)
def test_a_broken_file_never_stops_the_app_and_is_logged(config, caplog, text):
    config.parent.mkdir()
    config.write_bytes(text.encode("latin-1"))
    with caplog.at_level(logging.WARNING, logger="ardor"):
        app = App(Lab(), view, store="lab", theme="light")
    assert app.theme == "light"
    assert app.prefs.get("x") is None
    assert "ignoring the preferences file" in caplog.text


def test_an_oversized_file_is_ignored(config, caplog):
    config.parent.mkdir()
    config.write_text(json.dumps({"theme": "dark", "prefs": {"a": "x" * MAX_BYTES}}))
    with caplog.at_level(logging.WARNING, logger="ardor"):
        assert App(Lab(), view, store="lab").theme == "system"
    assert "bigger than" in caplog.text


def test_fields_of_the_wrong_type_are_ignored_and_the_rest_kept(config):
    config.parent.mkdir()
    config.write_text(json.dumps({"theme": "neon", "prefs": ["not", "a", "dict"]}))
    app = App(Lab(), view, store="lab", theme="light")
    assert app.theme == "light"
    assert app.prefs.get("not") is None
    config.write_text(json.dumps({"theme": "dark", "prefs": {"a": 1}}))
    again = App(Lab(), view, store="lab")
    assert (again.theme, again.prefs.get("a")) == ("dark", 1)


def test_an_unwritable_folder_is_logged_not_raised(tmp_path, monkeypatch, caplog):
    blocker = tmp_path / "blocked"
    blocker.write_text("a file where the folder should go")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(blocker))
    with caplog.at_level(logging.WARNING, logger="ardor"):
        prefs = Prefs("lab")
        prefs.set("a", 1)
    assert prefs.get("a") == 1
    assert "could not save" in caplog.text


@pytest.mark.parametrize(
    ("platform", "expected"),
    [("darwin", "Library/Application Support/lab"), ("win32", "appdata/lab"), ("linux", "xdg/lab")],
)
def test_the_folder_follows_the_system(tmp_path, monkeypatch, platform, expected):
    monkeypatch.setattr("ardor.store.sys.platform", platform)
    monkeypatch.setattr("ardor.store.Path.home", lambda: tmp_path)
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    assert Prefs("lab").path == tmp_path / expected / "prefs.json"


def test_a_file_nested_too_deep_is_ignored_not_a_crash(config, caplog):
    config.parent.mkdir()
    config.write_text("[" * 100_000 + "]" * 100_000)
    with caplog.at_level(logging.WARNING, logger="ardor"):
        app = App(Lab(), view, store="lab")
    assert app.prefs.get("x") is None
    assert "ignoring the preferences file" in caplog.text


def test_set_refuses_a_value_nested_too_deep(config):
    deep: list = []
    for _ in range(100_000):
        deep = [deep]
    with pytest.raises(ValueError, match="JSON"):
        Prefs("lab").set("deep", deep)
    Prefs("lab").set("fine", [[[1]]])


def test_a_relative_xdg_config_home_is_ignored(tmp_path, monkeypatch):
    monkeypatch.setattr("ardor.store.sys.platform", "linux")
    monkeypatch.setattr("ardor.store.Path.home", lambda: tmp_path)
    monkeypatch.setenv("XDG_CONFIG_HOME", "relative/dir")
    assert Prefs("lab").path == tmp_path / ".config" / "lab" / "prefs.json"


class Lang(State):
    def pt(self) -> None:
        set_locale("pt-BR")


def lang_view(s):
    yield Button("pt", on_click=Lang.pt, key="pt")


def test_the_locale_the_user_chose_wins_at_the_next_start(config):
    t = Tester(App(Lang(), lang_view, store="lab"))
    t.click("pt")
    t.close()
    assert json.loads(config.read_text())["locale"] == "pt-BR"
    assert App(Lang(), lang_view, store="lab").l10n.locale.tag == "pt-BR"
    assert App(Lang(), lang_view).l10n.locale.tag == "en"


def test_a_bad_locale_in_the_file_is_ignored(config):
    config.parent.mkdir(parents=True)
    for bad in ("klingon", ["pt-BR"], 3):
        config.write_text(json.dumps({"locale": bad}))
        assert App(Lang(), lang_view, store="lab", locale="de").l10n.locale.tag == "de-DE"


def test_a_locale_without_a_store_is_memory_only(config):
    t = Tester(App(Lang(), lang_view))
    t.click("pt")
    t.close()
    assert not config.parent.exists()


def test_data_is_saved_and_restored_in_its_own_file(config):
    app = App(Lab(), view, store="lab")
    app.data.set("runs", [{"rows": [1, 2]}])
    app.prefs.set("a", 1)
    again = App(Lab(), view, store="lab")
    assert again.data.get("runs") == [{"rows": [1, 2]}]
    assert again.data.get("a") is None
    assert again.prefs.get("a") == 1
    assert again.prefs.get("runs") is None
    assert (config.parent / "data.json").exists()


def test_data_over_its_cap_raises_and_changes_nothing(config):
    app = App(Lab(), view, store="lab")
    app.data.set("a", 1)
    with pytest.raises(ValueError, match="too big"):
        app.data.set("big", "x" * (DATA_MAX_BYTES + 1))
    assert app.data.get("big") is None
    assert app.data.get("a") == 1
    app.data.set("fits", "x" * (MAX_BYTES * 2))  # more than prefs would take


def test_data_lives_in_memory_without_a_store(config):
    app = App(Lab(), view)
    app.data.set("a", 1)
    assert app.data.get("a") == 1
    assert not config.parent.exists()


def test_a_path_is_the_folder_itself(config, tmp_path):
    folder = tmp_path / "x"
    app = App(Lab(), view, store=folder)
    app.prefs.set("a", 1)
    app.data.set("b", 2)
    assert (folder / "prefs.json").exists()
    assert (folder / "data.json").exists()
    again = App(Lab(), view, store=folder)
    assert (again.prefs.get("a"), again.data.get("b")) == (1, 2)
    assert not config.parent.exists()


def test_a_path_to_a_file_is_refused(tmp_path):
    file = tmp_path / "f"
    file.write_text("x")
    with pytest.raises(ValueError, match="folder"):
        App(Lab(), view, store=file)
