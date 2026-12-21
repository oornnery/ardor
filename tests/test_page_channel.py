"""`App.post` (push from any thread), `send` (the channel to a component), `chat_append` and async cancel."""

import asyncio
import threading
import time
from typing import Any

import pytest

from ardor import (
    App,
    ChatMessage,
    Column,
    State,
    Text,
    cancel,
    cancellable,
    chat_append,
    chat_append_end,
    send,
    terminal_write,
    toast,
)
from ardor.effects_page import DELTA_MAX, SEND_DATA_MAX, SEND_NAME_MAX
from ardor.terminals import STREAM_MAX, STREAMS_MAX
from ardor.testing import Tester


class Feed(State):
    log: tuple[int, ...] = ()
    last: int = 0
    steps: int = 0
    cleaned: bool = False
    stopped: bool = False
    running: bool = False

    def add(self, n: int) -> None:
        self.log = (*self.log, n)

    def set_last(self, n: int) -> None:
        self.last = n
        self.log = (*self.log, n)

    def notify(self) -> None:
        toast("pushed")
        send("gauge", "to", 70)
        terminal_write("t", "x")

    def boom(self) -> None:
        raise RuntimeError("boom")

    async def slow(self, n: int) -> None:
        await asyncio.sleep(0.01)
        self.add(n)

    async def loop(self) -> None:
        cancellable("job")
        self.running = True
        try:
            while True:
                await asyncio.sleep(0.01)
                self.steps += 1
        finally:
            self.running = False
            self.cleaned = True

    async def loop_again(self) -> None:
        await self.loop()

    def stop(self) -> None:
        cancel("job")
        self.stopped = True


def view(s: Feed):
    with Column():
        yield Text(f"{len(s.log)}/{s.steps}")


def make() -> tuple[App[Feed], Tester]:
    app = App(Feed(), view)
    return app, Tester(app)


def hold(t: Tester) -> tuple[threading.Thread, threading.Event]:
    """Block the worker thread (it takes the session lock for each job) until the event is set."""
    release, locked = threading.Event(), threading.Event()

    def grab() -> None:
        with t.session.lock:
            locked.set()
            release.wait(5)

    thread = threading.Thread(target=grab)
    thread.start()
    locked.wait(5)
    return thread, release


# ---------------------------------------------------------------- App.post


def test_post_from_another_thread_runs_the_handler_and_updates_the_view():
    app, t = make()
    worker = threading.Thread(target=lambda: app.post(Feed.add, 7))
    worker.start()
    worker.join()
    t.settle()
    assert t.state.log == (7,)
    assert t.texts() == ["1/0"]
    t.close()


def test_post_from_another_asyncio_loop_works():
    app, t = make()

    async def producer() -> None:
        for n in range(5):
            assert app.post(Feed.add, n)
            await asyncio.sleep(0)

    thread = threading.Thread(target=lambda: asyncio.run(producer()))
    thread.start()
    thread.join()
    t.settle()
    assert t.state.log == (0, 1, 2, 3, 4)
    t.close()


def test_post_keeps_the_order_of_each_calling_thread():
    app, t = make()
    count = 200

    def producer(base: int) -> None:
        for n in range(count):
            app.post(Feed.add, base + n)

    threads = [threading.Thread(target=producer, args=(base,)) for base in (0, 1000)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    t.settle()
    for base in (0, 1000):
        mine = [n for n in t.state.log if base <= n < base + count]
        assert mine == list(range(base, base + count))
    t.close()


def test_post_never_blocks_the_caller_even_when_the_worker_is_busy():
    app, t = make()
    blocker, release = hold(t)
    start = time.monotonic()
    for n in range(2000):
        assert app.post(Feed.add, n)
    assert time.monotonic() - start < 1.0
    release.set()
    blocker.join()
    t.settle()
    assert len(t.state.log) == 2000
    t.close()


def test_post_is_false_before_the_app_runs_and_after_it_stopped():
    app = App(Feed(), view)
    assert app.post(Feed.add, 1) is False
    t = Tester(app)
    assert app.post(Feed.add, 1) is True
    t.settle()
    t.close()
    assert app.post(Feed.add, 2) is False
    assert t.state.log == (1,)


def test_post_works_in_web_mode_and_is_false_once_the_server_stopped():
    from ardor.transport.web import run_web

    app = App(Feed(), view)
    result: list[State] = []
    server = threading.Thread(target=lambda: result.append(run_web(app, smoke=0.5, headless=True)))
    server.start()
    deadline = time.monotonic() + 5
    while not app.post(Feed.add, 1):  # False until the session exists
        assert time.monotonic() < deadline
        time.sleep(0.01)
    app.post(Feed.add, 2)
    server.join(10)
    assert isinstance(result[0], Feed)
    assert result[0].log == (1, 2)
    assert app.post(Feed.add, 3) is False


def test_post_runs_effects_inside_the_handler():
    app, t = make()
    app.post(Feed.notify)
    t.settle()
    assert t.toasts == ["pushed"]
    ops = [(p[0], p[1].get("name")) for p in t.patches if p[0] == "send"]
    assert ops == [("send", "to"), ("send", "write")]
    t.close()


def test_post_runs_an_async_handler_and_a_failing_one_does_not_stop_the_queue():
    app, t = make()
    app.post(Feed.boom)
    app.post(Feed.slow, 3)
    app.post(Feed.add, 4)
    t.settle()
    assert sorted(t.state.log) == [3, 4]
    assert len(t.toasts) == 1  # the error of `boom`
    t.close()


def test_post_with_a_key_replaces_a_post_still_waiting():
    app, t = make()
    blocker, release = hold(t)
    for n in range(100):
        app.post(Feed.set_last, n, key="tokens")
    app.post(Feed.add, 500)
    release.set()
    blocker.join()
    t.settle()
    assert t.state.log == (99, 500)  # one call with the latest value, at the place of the first one
    app.post(Feed.set_last, 1, key="tokens")  # after it ran, the key starts a new post
    t.settle()
    assert t.state.log == (99, 500, 1)
    t.close()


def test_post_rejects_something_that_is_not_callable():
    app, t = make()
    not_callable: Any = "add"
    with pytest.raises(TypeError):
        app.post(not_callable)
    t.close()


# ---------------------------------------------------------------- send


def new_messages(t: Tester, fn: Any, *args: Any) -> list[dict[str, Any]]:
    before = len(t.transport.messages)
    t.session.submit(t.session.apply_handler, fn, *args).result()
    t.settle()
    return t.transport.messages[before:]


def test_send_delivers_one_op_and_touches_neither_state_nor_tree():
    _, t = make()
    state = t.state
    sent = new_messages(t, lambda s: send("gauge", "to", {"value": 80, "label": "cpu"}))
    assert sent == [
        {"op": "patch", "patches": [["send", {"key": "gauge", "name": "to", "data": {"value": 80, "label": "cpu"}}]]}
    ]
    assert t.state == state
    t.close()


def test_send_without_data_sends_none_and_a_number_key_works():
    _, t = make()
    sent = new_messages(t, lambda s: send(3, "ping"))
    assert sent[0]["patches"] == [["send", {"key": 3, "name": "ping", "data": None}]]
    t.close()


@pytest.mark.parametrize(
    "call",
    [
        lambda: send("", "to"),
        lambda: send(True, "to"),
        lambda: send("k", ""),
        lambda: send("k", "n" * (SEND_NAME_MAX + 1)),
        lambda: send("k", "to", {1, 2}),
        lambda: send("k", "to", float("nan")),
        lambda: send("k", "to", "x" * SEND_DATA_MAX),
        lambda: send("k" * 200, "to"),
    ],
)
def test_send_rejects_bad_arguments_and_the_handler_is_discarded(call):
    _, t = make()
    sent = new_messages(t, lambda s: call())
    assert [m for m in sent if m["op"] == "patch" and any(p[0] == "send" for p in m["patches"])] == []
    assert len(t.toasts) == 1  # the ValueError became an app error
    t.close()


def test_send_for_a_key_nobody_has_is_not_an_error_in_python():
    _, t = make()
    sent = new_messages(t, lambda s: send("nobody", "to", 1))
    assert len(sent) == 1
    assert not t.toasts
    t.close()


# ---------------------------------------------------------------- chat_append


class Stream(State):
    text: str = ""
    streaming: bool = False
    marks: int = 0

    def start(self) -> None:
        self.streaming = True

    def add(self, delta: str) -> None:
        chat_append("answer", delta)

    def finish(self) -> None:
        self.text, self.streaming = "full text", False
        chat_append_end("answer")

    def other(self) -> None:
        self.marks += 1


def stream_view(s: Stream):
    with Column():
        yield ChatMessage(s.text, key="answer", streaming=s.streaming)
        yield ChatMessage("static", key="static")
        yield Text(str(s.marks))


def appended(t: Tester, name: str = "append") -> str:
    return "".join(p[1]["data"] for p in t.patches if p[0] == "send" and p[1]["name"] == name)


def run(t: Tester, fn: Any, *args: Any) -> None:
    t.session.submit(t.session.apply_handler, fn, *args).result()
    t.settle()


def test_chat_append_goes_to_the_page_and_adds_no_tree_patch():
    t = Tester(App(Stream(), stream_view))
    run(t, Stream.start)
    before = len(t.patches)
    for piece in ("Hel", "lo ", "**world**"):
        run(t, Stream.add, piece)
    new = t.patches[before:]
    assert [p[0] for p in new] == ["send"] * 3
    assert appended(t) == "Hello **world**"
    assert t.state.text == ""  # the State never holds the streamed text
    t.close()


def test_chat_append_keeps_the_text_and_a_rebuilt_message_gets_it_back():
    t = Tester(App(Stream(), stream_view))
    run(t, Stream.start)
    run(t, Stream.add, "one ")
    run(t, Stream.add, "two")
    t.send("answer", "ready")  # the page built the message again and asks for what it missed
    assert appended(t, "replay") == "one two"
    t.close()


def test_a_message_that_is_not_streaming_or_has_no_key_does_not_ask_for_a_replay():
    t = Tester(App(Stream(), stream_view))
    assert "ready" not in t.find("answer").events
    assert "ready" not in t.find("static").events
    run(t, Stream.start)
    assert "ready" in t.find("answer").events
    t.close()


def test_chat_append_end_drops_the_kept_text_and_clears_the_page_tail():
    t = Tester(App(Stream(), stream_view))
    run(t, Stream.start)
    run(t, Stream.add, "partial")
    run(t, Stream.finish)
    assert appended(t, "end") == ""
    assert [p[1]["name"] for p in t.patches if p[0] == "send"] == ["append", "end"]
    assert t.state.text == "full text"
    run(t, Stream.start)
    t.send("answer", "ready")
    assert appended(t, "replay") == ""  # nothing is kept after the end
    run(t, Stream.add, "again")
    t.send("answer", "ready")
    assert appended(t, "replay") == "again"  # a new stream starts from zero
    t.close()


def test_chat_append_keeps_only_the_last_characters_and_the_oldest_keys_go():
    t = Tester(App(Stream(), stream_view))
    run(t, Stream.start)
    block = "x" * DELTA_MAX
    for _ in range(STREAM_MAX // DELTA_MAX + 2):
        run(t, Stream.add, block)
    run(t, Stream.add, "END")
    kept = t.session.streams._buffers["answer"]
    assert kept.size == STREAM_MAX
    assert kept.text().endswith("xxxEND")
    for i in range(STREAMS_MAX + 1):
        run(t, lambda s, i=i: chat_append(f"k{i}", "x"))
    keys = list(t.session.streams._buffers)
    assert len(keys) == STREAMS_MAX
    assert "k0" not in keys
    t.close()


def test_chat_append_rejects_bad_arguments():
    t = Tester(App(Stream(), stream_view))
    too_big: Any = "x" * (DELTA_MAX + 1)
    not_text: Any = 5
    run(t, lambda s: chat_append("answer", too_big))
    run(t, lambda s: chat_append("answer", not_text))
    run(t, lambda s: chat_append("", "x"))
    run(t, lambda s: chat_append("answer", ""))  # empty is ignored, not an error
    assert len(t.toasts) == 3
    assert not appended(t)
    t.close()


# ---------------------------------------------------------------- cancel an async handler


def start(t: Tester, fn: Any) -> None:
    """Start a handler that never ends by itself: no `settle`, it would wait for it."""
    t.session.submit(t.session.apply_handler, fn).result()


def test_cancel_stops_an_async_handler_runs_its_finally_and_keeps_what_it_wrote():
    t = Tester(App(Feed(), view))
    start(t, Feed.loop)
    time.sleep(0.1)
    assert t.state.running
    t.session.submit(t.session.apply_handler, Feed.stop).result()
    t.settle()  # waits for the cancelled task to finish
    assert t.state.cleaned
    assert not t.state.running  # written by the `finally:`
    assert t.state.stopped
    steps = t.state.steps
    assert steps > 0
    time.sleep(0.1)
    assert t.state.steps == steps  # later awaits do not run
    t.close()


def test_an_async_handler_keeps_what_another_event_wrote_between_its_awaits():
    woke, go = threading.Event(), threading.Event()

    async def slow(s: Feed) -> None:
        await asyncio.sleep(0)
        woke.set()  # past the await: the draft is as old as this moment
        go.wait(2)
        s.steps = 5
        await asyncio.sleep(0)

    t = Tester(App(Feed(), view))
    start(t, slow)
    assert woke.wait(2)
    run(t, Feed.stop)  # lands while `slow` is between two awaits
    go.set()
    t.settle()
    assert t.state.steps == 5
    assert t.state.stopped
    t.close()


def test_cancel_with_no_running_handler_is_harmless():
    t = Tester(App(Feed(), view))
    run(t, Feed.stop)
    assert t.state.stopped
    assert not t.toasts
    t.close()


def test_starting_another_handler_with_the_same_key_cancels_the_first():
    t = Tester(App(Feed(), view))
    start(t, Feed.loop)
    time.sleep(0.05)
    start(t, Feed.loop_again)  # calls the same `cancellable("job")`
    time.sleep(0.05)
    assert t.state.cleaned  # the first one was cancelled
    t.session.submit(t.session.apply_handler, Feed.stop).result()
    t.settle()
    assert not t.state.running
    t.close()


def test_cancellable_outside_an_async_handler_is_an_error():
    t = Tester(App(Feed(), view))
    run(t, lambda s: cancellable("job"))
    assert len(t.toasts) == 1
    t.close()
