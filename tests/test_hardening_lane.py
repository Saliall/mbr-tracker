from threading import Event, Thread

import pytest

from task_lane import Lane, Rejected


def test_rejects_burst_and_cancels_to_free_capacity():
    lane = Lane(2)
    started, done = Event(), Event()
    replies = []

    def slow(cancelled):
        started.set()
        assert done.wait(3)
        return cancelled()

    def finish(v, err, *time):
        replies.append((v, err))

    try:
        lane.submit(1, slow, finish)
        assert started.wait(2)
        lane.submit(2, lambda _: None, finish)
        with pytest.raises(Rejected, match="full"):
            lane.submit(3, lambda _: None, finish)
        assert lane.cancel(key=2) and replies[0][1].startswith("Cancelled")
        lane.submit(3, lambda _: None, finish, mutates=True)
        assert not lane.cancel(key=3)
        assert lane.cancel(key=1)
    finally:
        done.set()
        lane.close()
    assert replies[1][1] == "Cancelled"
    assert replies[2] == (None, None)
    assert lane.metrics() == dict(queued=0, running=0, writes=0)


def test_close_drains_write_transaction_and_drops_queued_reads():
    lane = Lane(3)
    entered, release, closed = Event(), Event(), Event()
    replies = []

    def write(cancelled):
        entered.set()
        assert release.wait(3)
        assert not cancelled()
        return "committed"

    def close():
        lane.close()
        closed.set()

    lane.submit(1, write, lambda v, e, *_: replies.append((v, e)), mutates=True)
    assert entered.wait(1)
    lane.submit(
        2,
        lambda _: pytest.fail("queued read must not run"),
        lambda v, e, *_: replies.append((v, e)),
    )
    closer = Thread(target=close)
    closer.start()
    try:
        assert not closed.wait(0.05)
    finally:
        release.set()
        closer.join(3)
    assert closed.is_set()
    assert replies == [(None, "Cancelled before start"), ("committed", None)]


def test_worker_survives_operation_and_completion_errors():
    lane = Lane(4)
    arrived = Event()

    def fail(_):
        raise ValueError("injected operation failure")

    def fail_callback(value, err, *_):
        assert value is None and err == "injected operation failure"
        raise RuntimeError("injected callback failure")

    try:
        lane.submit(1, fail, fail_callback)
        lane.submit(
            2, lambda _: 42, lambda value, *_: arrived.set() if value == 42 else None
        )
        assert arrived.wait(2)
    finally:
        lane.close()


def test_running_sqlite_read_is_interrupted_and_connection_is_usable():
    import sqlite3
    from desktop import cancellable_query

    lane = Lane(2)
    started, ended = Event(), Event()
    replies = []

    def sql(cancelled):
        with sqlite3.connect(":memory:") as conn:
            cancellable_query(conn, cancelled)
            started.set()
            try:
                conn.execute(
                    "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n WHERE i<100000000) SELECT sum(i) FROM n"
                ).fetchone()
            except sqlite3.OperationalError as exc:
                assert "interrupted" in str(exc)
                conn.set_progress_handler(None, 0)
                assert conn.execute("SELECT 17").fetchone() == (17,)
                ended.set()
                raise

    try:
        lane.submit(1, sql, lambda _value, err, *_: replies.append(err))
        assert started.wait(2)
        assert lane.cancel(key=1)
        assert ended.wait(2)
    finally:
        lane.close()
    assert replies == ["Cancelled"]


def test_lane_cancels_monte_carlo_on_next_chunk_and_reuses_worker():
    from night_ranges import equity

    lane = Lane(2)
    first, release, reused = Event(), Event(), Event()
    replies = []
    calls = []

    def operation(cancelled):
        def probe():
            calls.append(1)
            if len(calls) == 1:
                first.set()
                if not release.wait(5):
                    raise RuntimeError("Harness release timed out")
                return False
            return cancelled()

        return equity(["Ah", "Kd"], [], ["AA,JJ,AKs,QJs"],
                      seed=787, samples=50000, cancelled=probe)

    try:
        lane.submit(1, operation, lambda _value, error, *_: replies.append(error), tag="compute")
        assert first.wait(5)
        assert lane.cancel(tag="compute")
        lane.submit(2, lambda _: 1, lambda result, *_: reused.set() if result == 1 else None)
        release.set()
        assert reused.wait(5)
    finally:
        release.set()
        lane.close()
    assert len(calls) == 2
    assert replies == ["Cancelled"]
