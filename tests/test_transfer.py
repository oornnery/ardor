"""FileUpload and TransferList: what arrives from the page and the native transport is validated before the handler."""

import pytest

from ardor import App, FileUpload, State, TransferList
from ardor.testing import Tester

OPTIONS = [("a", "Alfa"), ("b", "Beta"), ("c", "Gama")]


class Up(State):
    got: tuple[dict, ...] = ()
    removed: int = -1
    files: tuple[tuple[str, int], ...] = (("a.txt", 2048), ("b.png", 10))

    def add(self, files):
        self.got = (*self.got, *files)

    def drop(self, index):
        self.removed = index


def upload(**kwargs):
    def view(s):
        yield FileUpload(s.files, on_files=Up.add, on_remove=Up.drop, key="up", **kwargs)

    return Tester(App(Up(), view))


def sent(name="a.png", size=10, kind="image/png", **extra):
    return [{"name": name, "size": size, "type": kind, **extra}]


def test_files_are_listed_with_sizes_and_removable():
    t = upload()
    assert t.find("up").props["files"] == [{"name": "a.txt", "size": "2 KB"}, {"name": "b.png", "size": "10 B"}]
    assert t.find("up").props["removable"] is True
    t.send("up", "remove", 1)
    assert t.state.removed == 1


@pytest.mark.parametrize("bad", [-1, 2, "0", True, None])
def test_remove_index_must_be_in_the_list(bad):
    t = upload()
    t.send("up", "remove", bad)
    assert t.state.removed == -1


def test_page_files_arrive_without_a_path():
    t = upload()
    t.send("up", "files", sent(path="/etc/passwd"))
    assert t.state.got == ({"name": "a.png", "size": 10, "type": "image/png"},)


@pytest.mark.parametrize("name", ["../x.png", "a/b.png", "a\\b.png", "..", ""])
def test_dangerous_names_are_refused(name):
    t = upload()
    t.send("up", "files", sent(name=name))
    assert t.state.got == ()


@pytest.mark.parametrize("bad", ["x", [], [{"name": "a", "size": -1}], [{"name": "a"}], sent() * 11])
def test_malformed_page_data_is_refused(bad):
    t = upload()
    t.send("up", "files", bad)
    assert t.state.got == ()


def test_accept_filters_by_extension_and_mime():
    t = upload(accept=(".txt", "image/*"), multiple=True)
    t.send("up", "files", sent("a.png") + sent("b.txt", kind="") + sent("c.pdf", kind="application/pdf"))
    assert [f["name"] for f in t.state.got] == ["a.png", "b.txt"]


def test_max_size_refuses_the_big_ones():
    t = upload(max_size=100, multiple=True)
    t.send("up", "files", sent("a.png", 100) + sent("b.png", 101))
    assert [f["name"] for f in t.state.got] == ["a.png"]


def test_single_mode_refuses_several_files():
    t = upload()
    t.send("up", "files", sent("a.png") + sent("b.png"))
    assert t.state.got == ()


def test_dropped_paths_carry_the_real_path_and_obey_the_rules(tmp_path):
    (tmp_path / "ok.png").write_bytes(b"12345")
    (tmp_path / "big.png").write_bytes(b"x" * 50)
    (tmp_path / "no.txt").write_text("x")
    t = upload(accept=(".png",), max_size=10, multiple=True)
    t.drop("up", [str(tmp_path / n) for n in ("ok.png", "big.png", "no.txt")] + ["relativo.png", str(tmp_path)])
    (file,) = t.state.got
    assert (file["name"], file["size"], file["path"]) == ("ok.png", 5, str(tmp_path / "ok.png"))


def test_disabled_ignores_everything(tmp_path):
    (tmp_path / "a.png").write_bytes(b"1")
    t = upload(disabled=True)
    t.send("up", "files", sent())
    t.drop("up", [str(tmp_path / "a.png")])
    assert t.state.got == ()


def test_description_summarizes_the_rules():
    props = FileUpload(accept=(".png",), max_size=2048).props
    assert props["description"] == ".png, up to 2 KB"


@pytest.mark.parametrize("size", [0, -1, True])
def test_max_size_must_be_positive(size):
    with pytest.raises(ValueError, match="max_size"):
        FileUpload(max_size=size)


def test_long_state_list_still_renders():
    assert len(FileUpload(["x"] * 11).props["files"]) == 11  # list from the state: draws, does not raise


# ---------------------------------------------------------------- TransferList


class Pick(State):
    chosen: tuple[str, ...] = ("b",)
    seen: tuple = ()

    def seen_it(self, value):
        self.seen = (*self.seen, value)


def transfer(**kwargs):
    def view(s):
        yield TransferList(OPTIONS, Pick.chosen, key="tl", **kwargs)

    return Tester(App(Pick(), view))


def test_value_comes_from_the_state_and_unknown_values_are_dropped():
    assert transfer().find("tl").props["value"] == ["b"]
    assert TransferList(OPTIONS, ("x", "a")).props["value"] == ["a"]


def test_change_writes_the_field_in_order():
    t = transfer()
    t.send("tl", "change", ["b", "a", "c"])
    assert t.state.chosen == ("b", "a", "c")


@pytest.mark.parametrize("bad", ["a", ["z"], [1], None, [["a"]]])
def test_values_outside_options_are_refused(bad):
    t = transfer()
    t.send("tl", "change", bad)
    assert t.state.chosen == ("b",)


def test_duplicates_collapse():
    t = transfer()
    t.send("tl", "change", ["a", "a"])
    assert t.state.chosen == ("a",)


def test_on_change_is_validated_too():
    def view(s):
        yield TransferList(OPTIONS, s.chosen, on_change=Pick.seen_it, key="tl")

    t = Tester(App(Pick(), view))
    t.send("tl", "change", ["c"])
    t.send("tl", "change", ["nope"])
    assert t.state.seen == (("c",),)
    assert t.state.chosen == ("b",)


@pytest.mark.parametrize("bad", [("only one",)])
def test_titles_must_be_a_pair(bad):
    with pytest.raises(ValueError, match="titles"):
        TransferList(OPTIONS, titles=bad)


def test_native_name_the_page_could_not_send_still_renders(tmp_path):
    name = "Capture 10.00\u202fAM.png"  # macOS narrow space: the page could not send it, the system can
    (tmp_path / name).write_bytes(b"1")
    t = upload(multiple=True)
    t.drop("up", [str(tmp_path / name)])
    assert t.state.got[0]["name"] == name
    assert FileUpload(t.state.got).props["files"][0]["name"] == name


def test_accept_ignores_case():
    t = upload(accept=(".PNG", "Image/*"))
    t.send("up", "files", [{"name": "a.png", "size": 1, "type": "image/png"}])
    assert len(t.state.got) == 1


def test_duplicate_values_collapse():
    assert TransferList([("a", "A"), ("b", "B")], ("a", "a", "b")).props["value"] == ["a", "b"]
