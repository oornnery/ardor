"""Whiteboard: the page sends what changed (ids in order, new shapes, changed fields), not the whole board."""

import http.client
import json
import threading
import time
from dataclasses import replace
from typing import Any

import pytest

from ardor import App, Shape, State, Whiteboard
from ardor.components.whiteboard.whiteboard import (
    BODY_SPARE,
    MAX_BODY,
    MAX_ID,
    MAX_IMAGE_BYTES,
    MAX_SHAPES,
    MAX_SRC,
    MAX_TEXT,
    MAX_TOTAL_SRC,
)
from ardor.testing import Tester

from .wire import delta

BIG = "data:image/png;base64," + "A" * 700_000  # one of the images that a small change must not send again
HELD = "pictures/mine.png"  # a local picture only the app can put on the board
PEN = Shape("pen", "pen", 5, 5, 10, 10, points=((0, 0), (5, 5), (10, 10)))
START = (
    Shape("a", "rect", 0, 0, 10, 10),
    Shape("b", "ellipse", 50, 0, 10, 10),
    Shape("l", "arrow", 10, 5, 40, 0, start="a", end="b"),
    PEN,
    Shape("big", "image", 0, 100, 80, 80, src=BIG),
    Shape("mine", "image", 100, 100, 80, 80, src=HELD),
)


class Board(State):
    shapes: tuple[Shape, ...] = START
    got: tuple[Shape, ...] = ()

    def draw(self, shapes: tuple[Shape, ...]) -> None:
        self.got = shapes


def view(s: Board):
    yield Whiteboard(Board.shapes, key="wb")
    yield Whiteboard(s.shapes, on_change=Board.draw, key="manual")


def make() -> Tester:
    return Tester(App(Board(), view))


def by_id(t: Tester) -> dict[str, Shape]:
    return {s.id: s for s in t.state.shapes}


def test_moving_a_shape_sends_only_its_new_position():
    t = make()
    moved = replace(START[0], x=30, y=40)
    payload = delta(START, tuple(moved if s.id == "a" else s for s in START))
    assert payload == {"order": [s.id for s in START], "shapes": [{"id": "a", "x": 30, "y": 40}]}
    t.send("wb", "change", payload)
    assert t.state.shapes[0] == moved
    assert t.state.shapes[1:] == START[1:]  # the rest, the big image included, is untouched


def test_a_board_with_big_images_takes_a_move_in_a_small_payload():
    t = make()
    after = tuple(replace(s, x=s.x + 7) if s.id in ("pen", "mine") else s for s in START)
    payload = delta(START, after)
    assert len(json.dumps(payload)) < 500  # the 700 KB image and the points of the stroke stay home
    t.send("wb", "change", payload)
    assert by_id(t)["pen"].x == 12
    assert by_id(t)["pen"].points == PEN.points
    assert by_id(t)["big"].src == BIG


def test_a_new_shape_comes_whole():
    t = make()
    new = Shape("n", "note", 5, 5, 30, 30, text="hi", color="warning")
    payload = delta(START, (*START, new))
    assert payload["shapes"] == [new.to_json()]
    t.send("wb", "change", payload)
    assert t.state.shapes[-1] == new
    assert len(t.state.shapes) == len(START) + 1


def test_a_shape_missing_from_the_order_is_deleted_and_connectors_to_it_are_freed():
    t = make()
    t.send("wb", "change", delta(START, tuple(s for s in START if s.id != "b")))
    assert "b" not in by_id(t)
    assert (by_id(t)["l"].start, by_id(t)["l"].end) == ("a", "")  # the arrow pointed at "b"


def test_a_new_order_alone_moves_the_layers():
    t = make()
    back = tuple(reversed(START))
    payload = delta(START, back)
    assert payload["shapes"] == []
    t.send("wb", "change", payload)
    assert t.state.shapes == back


def test_the_bound_field_and_on_change_get_the_same_whole_list():
    t = make()
    payload = delta(START, tuple(replace(s, color="primary") if s.id == "a" else s for s in START))
    t.send("manual", "change", payload)
    assert [s.id for s in t.state.got] == [s.id for s in START]
    assert t.state.got[0].color == "primary"
    assert t.state.shapes == START  # `manual` is not bound


@pytest.mark.parametrize(
    "bad",
    [
        {"order": ["a", "ghost"], "shapes": []},  # neither on the board nor sent
        {"order": ["a", "a"], "shapes": []},
        {"order": ["a"], "shapes": [{"id": "a", "x": 1}, {"id": "a", "x": 2}]},  # sent twice
        {"order": ["a"], "shapes": [{"id": "b", "x": 1}]},  # sent, but not in the order
        {"order": ["new"], "shapes": [{"id": "new"}]},  # a new shape needs its type
        {"order": ["a"], "shapes": [{"x": 1}]},  # no id
        {"order": ["a"], "shapes": [{"id": "a", "extra": 1}]},
        {"order": ["a"], "shapes": [{"id": "a", "x": "1"}]},
        {"order": ["a"], "shapes": [{"id": "a", "type": "star"}]},
        {"order": ["a"], "shapes": [{"id": "a", "points": [[0, 0]]}]},  # only a stroke has points
        {"order": [1], "shapes": []},
        {"order": [["a"]], "shapes": []},
        {"order": "a", "shapes": []},
        {"order": None, "shapes": []},  # only with `gone`
        {"order": ["a"], "shapes": [], "gone": [1]},
        {"order": ["a", "a"], "shapes": [], "gone": []},
        {"order": ["a"], "shapes": [], "gone": [], "again": [["a"]]},
        {"order": ["a"], "shapes": [], "gone": [], "again": None},
        {"order": ["a"]},
        {"order": ["a"], "shapes": [], "more": 1},
        {"order": [f"s{i}" for i in range(MAX_SHAPES + 1)], "shapes": []},
        [{"id": "a", "type": "rect"}],  # the old format: the whole list
        None,
    ],
)
def test_a_change_that_names_what_nobody_has_is_refused(bad):
    t = make()
    t.send("wb", "change", bad)
    assert t.state.shapes == START


def test_a_change_made_before_a_board_of_the_app_goes_over_it():
    held = (Shape("x", "rect"), *(replace(s, y=9) for s in START if s.id not in ("b", "l")))
    t = Tester(App(Board(shapes=held), view))
    order = ["a", "b", "l", "big", "mine", "n"]  # "pen" removed, "n" new; the page never saw "x", nor that "b" went
    new = Shape("n", "note", text="hi")
    changed = [{"id": "a", "x": 5}, {"id": "b", "x": 1}, new.to_json()]
    t.send("wb", "change", {"n": "c1", "order": order, "shapes": changed, "gone": ["pen"]})
    assert [s.id for s in t.state.shapes] == ["x", "a", "big", "mine", "n"]
    assert (by_id(t)["a"].x, by_id(t)["a"].y) == (5, 9)


def test_a_new_shape_told_again_stays_out_only_when_the_app_got_it_and_did_not_keep_it():
    def told(again: list[str], x: int) -> dict[str, Any]:
        order = [*(s.id for s in START), "n"]
        return {"order": order, "shapes": [new.to_json(), {"id": "a", "x": x}], "gone": [], "again": again}

    class Renames(Board):
        def draw(self, shapes: tuple[Shape, ...]) -> None:
            self.shapes = tuple(replace(s, id="srv") if s.id == "n" else s for s in shapes)

    def renamed(s: Renames):
        yield Whiteboard(s.shapes, on_change=Renames.draw, key="wb")

    new = Shape("n", "note", text="hi")
    t = make()
    t.send("manual", "change", told(["n"], 1))  # the first change with it never arrived
    assert t.state.got[-1] == new
    t.send("manual", "change", told(["n"], 2))  # nor does this app put the list back in the state
    assert t.state.got == (replace(START[0], x=2), *START[1:], new)

    t = Tester(App(Renames(), renamed))
    t.send("wb", "change", told([], 1))
    t.send("wb", "change", told(["n"], 2))
    assert [s.id for s in t.state.shapes] == [*(s.id for s in START), "srv"]
    assert t.state.shapes[0].x == 2
    t.send("wb", "change", told([], 3) | {"order": [*(s.id for s in START), "srv", "n"]})  # brought back by the user
    assert len(t.state.shapes) == len(START) + 2


def test_a_board_says_which_change_of_the_page_it_counts_refused_or_not():
    t = make()
    t.send("wb", "change", {"n": "c1", "order": None, "shapes": [{"id": "a", "x": "bad"}], "gone": []})
    assert t.state.shapes == START
    t.send("wb", "change", {"n": "c2", "order": None, "shapes": [{"id": "a", "x": 3}], "gone": []})
    names = [p[2:] for p in t.patches if p[0] == "set" and p[2] in ("took", "shapes")]
    assert [name for name, *_ in names][:2] == ["took", "shapes"]
    assert names[0][1] == "c2"


def test_a_text_over_the_limit_in_a_changed_field_is_refused():
    t = make()
    t.send("wb", "change", {"order": ["a"], "shapes": [{"id": "a", "text": "x" * (MAX_TEXT + 1)}]})
    assert t.state.shapes == START


def test_a_new_local_file_is_refused_through_the_delta_but_the_one_held_may_stay():
    t = make()
    order = [s.id for s in START]
    t.send("wb", "change", {"order": order, "shapes": [{"id": "mine", "src": "/etc/passwd"}]})
    assert by_id(t)["mine"].src == HELD
    t.send(
        "wb", "change", {"order": [*order, "n"], "shapes": [{"id": "n", "type": "image", "src": "file:///etc/hosts"}]}
    )
    assert "n" not in by_id(t)
    t.send("wb", "change", {"order": order, "shapes": [{"id": "mine", "x": 3, "src": HELD}]})
    assert (by_id(t)["mine"].x, by_id(t)["mine"].src) == (3, HELD)
    t.send("wb", "change", {"order": [*order, "n"], "shapes": [{"id": "n", "type": "image", "src": HELD}]})
    assert by_id(t)["n"].src == HELD  # the board holds that file already


def test_total_image_data_is_still_capped_over_the_delta():
    t = make()
    near = "data:image/png;base64," + "A" * (MAX_SRC - 100)
    count = MAX_TOTAL_SRC // len(near) + 1
    pics = [{"id": f"i{n}", "type": "image", "src": near} for n in range(count)]
    t.send("wb", "change", {"order": [*(s.id for s in START), *(p["id"] for p in pics)], "shapes": pics})
    assert t.state.shapes == START


def test_the_page_gets_the_limits_python_enforces():
    limits = Whiteboard(()).props["limits"]
    assert limits == {"body": MAX_BODY, "image": MAX_IMAGE_BYTES, "src": MAX_SRC, "total": MAX_TOTAL_SRC}


def test_the_biggest_image_fits_a_request_next_to_the_longest_id_list():
    """One limit for every mode, derived from the request cap: the worst change still fits `MAX_BODY`."""
    src = "data:image/png;base64," + "A" * (MAX_SRC - 22)
    assert len(src) == MAX_SRC
    assert (MAX_IMAGE_BYTES + 2) // 3 * 4 + len("data:image/svg+xml;base64,") <= MAX_SRC  # a file of that size fits
    ids = [f"{n:0{MAX_ID}d}" for n in range(MAX_SHAPES)]
    shape = {**Shape("x", "image", src=src).to_json(), "id": ids[0], "text": "€" * MAX_TEXT}
    event = {"id": 10**9, "name": "change", "data": {"order": ids, "shapes": [shape]}}
    size = len(json.dumps(event, ensure_ascii=False, separators=(",", ":")).encode())
    assert size <= MAX_BODY
    assert MAX_BODY - size < BODY_SPARE * 2  # and the spare is not wasteful


# ---------------------------------------------------------------- over HTTP (--web)


def serve(monkeypatch, app: App) -> tuple[str, str, dict[str, Any]]:
    from ardor.transport import web

    monkeypatch.setenv("ARDOR_NO_BROWSER", "1")
    printed: list[str] = []
    monkeypatch.setattr("builtins.print", lambda *a, **k: printed.append(" ".join(map(str, a))))
    result: dict[str, Any] = {}
    thread = threading.Thread(target=lambda: result.update(state=web.run_web(app, smoke=4)), daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not printed and time.monotonic() < deadline:
        time.sleep(0.01)
    host, token = printed[0].split(" at ")[1].removeprefix("http://").split("/#token=")
    result["thread"] = thread
    return host, token, result


def find(node: dict[str, Any], key: str) -> int | None:
    if node.get("k") == key:
        return node["id"]
    for child in node.get("c", []):
        if (found := find(child, key)) is not None:
            return found
    return None


HUNG_UP = 0  # no status: the server closed the connection on a body it refuses


def post(host: str, token: str, path: str, body: dict[str, Any]) -> int:
    conn = http.client.HTTPConnection(host, timeout=5)
    try:
        conn.request("POST", path, json.dumps(body), {"X-Ardor-Token": token, "Content-Type": "application/json"})
        status = conn.getresponse().status
    except ConnectionError:  # reset, aborted or broken pipe, by system
        status = HUNG_UP  # the server answered 413 and closed before the whole body left (seen on macOS)
    conn.close()
    return status


def test_web_a_board_holding_1_5_mb_of_images_accepts_a_move(monkeypatch):
    pic = "data:image/png;base64," + "A" * 750_000
    shapes = (Shape("r", "rect", 0, 0, 10, 10), Shape("p1", "image", src=pic), Shape("p2", "image", src=pic))
    host, token, result = serve(monkeypatch, App(Board(shapes=shapes), view))
    stream = http.client.HTTPConnection(host, timeout=5)
    stream.request("GET", f"/api/stream?token={token}")
    reply = stream.getresponse()
    assert post(host, token, "/api/ready", {}) == 200
    mount = json.loads(reply.readline().decode().removeprefix("data: "))
    node = find(mount["tree"], "wb")
    whole = {"order": ["r", "p1", "p2"], "shapes": [{**s.to_json(), "x": 20} for s in shapes]}
    assert post(host, token, "/api/event", {"id": node, "name": "change", "data": whole}) in (
        413,
        HUNG_UP,
    )  # the old way
    moved = delta(shapes, (replace(shapes[0], x=20), *shapes[1:]))
    assert post(host, token, "/api/event", {"id": node, "name": "change", "data": moved}) == 200
    stream.close()
    result["thread"].join(timeout=8)
    assert [s.x for s in result["state"].shapes] == [20, 0, 0]
    assert result["state"].shapes[1:] == shapes[1:]
