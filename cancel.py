"""Stopping an answer or a video while it is being made (the Stop button).

Each job has a Token. The job's code calls check() between its steps, which raises
Cancelled once the student pressed Stop, and stops(fn) around a step that blocks (FFmpeg,
a request to LM Studio), so that step is ended at once too.

Cancelled is a BaseException on purpose: the many "except Exception: try the next way"
of this app must never swallow it.
"""
import contextvars
import threading
from contextlib import contextmanager


class Cancelled(BaseException):
    """The student pressed Stop."""


class Token:
    def __init__(self):
        self._event, self._lock, self._stops = threading.Event(), threading.Lock(), []

    @property
    def cancelled(self):
        return self._event.is_set()

    def check(self):
        if self._event.is_set():
            raise Cancelled()

    def cancel(self):
        with self._lock:
            self._event.set()
            stops, self._stops = self._stops, []
        for stop in stops:
            _quietly(stop)

    @contextmanager
    def stops(self, stop):
        """While this block runs, cancel() also calls stop()."""
        with self._lock:
            late = self._event.is_set()
            if not late:
                self._stops.append(stop)
        if late:
            _quietly(stop)
        try:
            yield
        finally:
            with self._lock:
                if stop in self._stops:
                    self._stops.remove(stop)


def _quietly(stop):
    try:
        stop()
    except Exception:
        pass                                  # it ended by itself just now


_none = Token()                               # work that nobody can stop (the command line, tests)
_current = contextvars.ContextVar("cancel_token", default=_none)


def use(token):
    """This thread's work belongs to this token."""
    _current.set(token)


def check():
    _current.get().check()


def active():
    """True when this work can be stopped."""
    return _current.get() is not _none


def stops(stop):
    return _current.get().stops(stop) if active() else _nothing()


@contextmanager
def _nothing():
    yield


def carried(fn):
    """fn for a thread pool: it runs with this thread's token (pools do not pass it on)."""
    token = _current.get()

    def run(*args, **kwargs):
        before = _current.set(token)
        try:
            token.check()
            return fn(*args, **kwargs)
        finally:
            _current.reset(before)
    return run
