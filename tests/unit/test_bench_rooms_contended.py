"""`bench/rooms.py --writers`: the contended arm fails rather than time an idle store (#1129).

A writer thread's exception never reaches the thread that joins it, so before this the arm
returned an ordinary timing row after its only writer had died: the cold arm under the
contended label. These drive the real `contended` against a small real store.

`bench/rooms.py` is a script, not a package: importing it sets `CHAT_FSYNC` and prepends
`src` to `sys.path`. Both are pinned through monkeypatch so neither outlives the test.
"""

import importlib.util
import os
import sys
import threading
import time
from pathlib import Path

import pytest

import store

BENCH = Path(__file__).resolve().parents[2] / "bench" / "rooms.py"


@pytest.fixture
def rooms(monkeypatch, tmp_path):
    monkeypatch.setenv("CHAT_FSYNC", os.environ.get("CHAT_FSYNC", "0"))
    monkeypatch.setattr(sys, "path", list(sys.path))
    spec = importlib.util.spec_from_file_location("bench_rooms_under_test", BENCH)
    assert spec is not None and spec.loader is not None
    bench = importlib.util.module_from_spec(spec)
    # The script's `@dataclass` resolves annotations through sys.modules[__module__].
    monkeypatch.setitem(sys.modules, "bench_rooms_under_test", bench)
    spec.loader.exec_module(bench)
    assert bench.store is store
    bench.build(tmp_path, rooms=4, deep=2, depth=3)
    return bench, tmp_path


def test_a_writer_that_dies_fails_the_arm(rooms, monkeypatch):
    bench, root = rooms

    def broken(*args, **kwargs):
        raise OSError("injected write failure")

    monkeypatch.setattr(store, "_write_record", broken)
    with pytest.raises(RuntimeError, match="a writer failed") as caught:
        bench.contended(root, limit=4, reps=3, writers=1, deep=2)
    assert isinstance(caught.value.__cause__, OSError)


def test_a_writer_that_dies_after_its_first_write_fails_the_arm(rooms, monkeypatch):
    bench, root = rooms
    real = store._write_record
    calls = []

    def flaky(*args, **kwargs):
        calls.append(args)
        if len(calls) > 1:
            raise OSError("injected write failure")
        return real(*args, **kwargs)

    monkeypatch.setattr(store, "_write_record", flaky)
    with pytest.raises(RuntimeError, match="a writer failed"):
        bench.contended(root, limit=4, reps=3, writers=1, deep=2)


def test_a_writer_stalled_through_the_whole_arm_fails_it(rooms, monkeypatch):
    # Alive but landing nothing while the walk is timed: no exception to propagate, and
    # still not a contended measurement.
    bench, root = rooms
    real = store._write_record
    calls = []

    def stalls(*args, **kwargs):
        calls.append(args)
        if len(calls) > 1:
            time.sleep(0.5)
        return real(*args, **kwargs)

    monkeypatch.setattr(store, "_write_record", stalls)
    with pytest.raises(RuntimeError, match="no write landed"):
        bench.contended(root, limit=4, reps=1, writers=1, deep=2)


def test_a_first_write_stall_does_not_hide_a_peer_failure(rooms, monkeypatch):
    # If writer 0 blocks inside its first _write_record, a peer failure must still
    # surface. Waiting only on that first event would hang, and the arm would never
    # reach failed() or cleanup. The blocked writer is released so join can finish.
    bench, root = rooms
    real = store._write_record
    entered = threading.Event()
    release = threading.Event()

    def wrapped(*args, **kwargs):
        name = args[1]
        if name == "bench-d000000":
            entered.set()
            if not release.wait(timeout=5):
                raise RuntimeError("test never released the blocked writer")
            return real(*args, **kwargs)
        if name == "bench-d000001":
            raise OSError("injected write failure")
        return real(*args, **kwargs)

    def unblock():
        if entered.wait(timeout=5):
            time.sleep(0.05)
            release.set()

    monkeypatch.setattr(store, "_write_record", wrapped)
    helper = threading.Thread(target=unblock, daemon=True)
    helper.start()
    t0 = time.monotonic()
    try:
        with pytest.raises(RuntimeError, match="a writer failed") as caught:
            bench.contended(root, limit=4, reps=3, writers=2, deep=2)
        assert isinstance(caught.value.__cause__, OSError)
        # Must not sit on the blocked first-write event until the 5s startup bound.
        assert time.monotonic() - t0 < 2
    finally:
        release.set()
        helper.join(timeout=1)


def test_healthy_writers_still_produce_a_row(rooms):
    bench, root = rooms
    row = bench.contended(root, limit=4, reps=3, writers=2, deep=2)
    assert set(row) == {"median", "min", "max"}
    assert 0 < row["min"] <= row["median"] <= row["max"]


def test_a_failed_start_does_not_leak_an_already_started_writer(rooms, monkeypatch):
    # The start loop used to run before try/finally, so a failure starting writer 1
    # left writer 0 unsignalled and unjoined. Start is inside the cleanup boundary
    # and only started threads are joined: the original exception survives and the
    # already-started writer stops.
    bench, root = rooms
    real_write = store._write_record
    real_start = threading.Thread.start
    entered = threading.Event()
    release = threading.Event()
    writer0: threading.Thread | None = None
    starts = 0

    def wrapped_write(*args, **kwargs):
        if args[1] == "bench-d000000" and not entered.is_set():
            entered.set()
            if not release.wait(timeout=5):
                raise RuntimeError("test never released the blocked writer")
        return real_write(*args, **kwargs)

    def wrapped_start(self, *args, **kwargs):
        nonlocal starts, writer0
        if starts >= 1:
            # Writer 0 is already running; release so cleanup can join, then raise
            # the original start failure.
            entered.wait(timeout=5)
            release.set()
            raise RuntimeError("can't start new thread")
        starts += 1
        writer0 = self
        return real_start(self, *args, **kwargs)

    monkeypatch.setattr(store, "_write_record", wrapped_write)
    monkeypatch.setattr(threading.Thread, "start", wrapped_start)
    try:
        with pytest.raises(RuntimeError, match="can't start new thread"):
            bench.contended(root, limit=4, reps=3, writers=2, deep=2)
        assert writer0 is not None
        assert not writer0.is_alive()
    finally:
        release.set()
