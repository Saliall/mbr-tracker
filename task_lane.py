"""Bounded local worker lanes; reads are cooperatively cancellable, writes drain."""

import logging

from collections import OrderedDict
from dataclasses import dataclass, field
from threading import Condition, Event, Thread
from time import perf_counter


class Rejected(RuntimeError):
    """Call was not admitted; the operation did not start."""


@dataclass
class Entry:
    key: int
    operation: object
    done: object
    mutates: bool
    tag: str | None
    created: float = field(default_factory=perf_counter)
    cancel: Event = field(default_factory=Event)


class Lane:
    """One bounded FIFO worker. Callbacks are invoked once outside its lock."""

    def __init__(self, limit, name="mbr-worker"):
        if limit < 1:
            raise ValueError("Invalid worker size")
        self.limit = limit
        self.cv = Condition()
        self.pending = OrderedDict()
        self.running = None
        self.closed = False
        self.worker = Thread(target=self._serve, name=name)
        self.worker.start()

    def submit(self, key, operation, done, *, mutates=False, tag=None):
        with self.cv:
            total = len(self.pending) + bool(self.running)
            if self.closed or total >= self.limit:
                raise Rejected(
                    "Local worker queue is full or shutting down. Request was not started."
                )
            items = [*self.pending.values(), *([self.running] if self.running else [])]
            if any(e.key == key or (tag is not None and tag == e.tag) for e in items):
                raise Rejected("Duplicate active request")
            self.pending[key] = Entry(key, operation, done, mutates, tag)
            self.cv.notify()

    def metrics(self):
        with self.cv:
            return dict(
                queued=len(self.pending),
                running=int(self.running is not None),
                writes=sum(e.mutates for e in self.pending.values())
                + int(self.running is not None and self.running.mutates),
            )

    def _cancel_locked(self, match):
        removed = []
        found = False
        for key, e in list(self.pending.items()):
            if not e.mutates and match(e):
                found = True
                removed.append(self.pending.pop(key))
        e = self.running
        if e and not e.mutates and match(e):
            found = True
            e.cancel.set()
        return found, removed

    @staticmethod
    def _finish(entry, value, error, queued, elapsed):
        try:
            entry.done(value, error, queued, elapsed)
        except Exception as exc:
            # Never include the request payload or exception text in diagnostics.
            logging.getLogger(__name__).warning(
                "Worker completion failed: %s", type(exc).__name__
            )

    def _finish_cancelled(self, items):
        for e in items:
            self._finish(e, None, "Cancelled before start", 0.0, 0.0)

    def cancel(self, *, key=None, tag=None, all_reads=False):
        with self.cv:
            found, items = self._cancel_locked(
                lambda e: (
                    all_reads
                    or (key is not None and e.key == key)
                    or (tag is not None and e.tag == tag)
                )
            )
        self._finish_cancelled(items)
        return found

    def close(self):
        with self.cv:
            self.closed = True
            _, items = self._cancel_locked(lambda e: True)
            self.cv.notify_all()
        self._finish_cancelled(items)
        self.worker.join()

    def _serve(self):
        while True:
            with self.cv:
                while not self.pending and not self.closed:
                    self.cv.wait()
                if not self.pending:
                    return
                _, e = self.pending.popitem(last=False)
                self.running = e
            start = perf_counter()
            try:
                result = e.operation(e.cancel.is_set)
                error = None
            except Exception as exc:
                result = None
                error = str(exc) or exc.__class__.__name__
            elapsed = perf_counter() - start
            if e.cancel.is_set() and not e.mutates:
                result = None
                error = "Cancelled"
            with self.cv:
                self.running = None
            self._finish(e, result, error, start - e.created, elapsed)
