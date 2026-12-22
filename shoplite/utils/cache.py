"""A small time-based cache for read-only report queries, so dashboard refreshes are cheap."""

import functools

from shoplite.utils import clock

_store = {}


def cached(seconds):
    """Cache a function's result for some seconds, per arguments."""
    def deco(fn):
        @functools.wraps(fn)
        def inner(*a, **kw):
            k = (fn.__qualname__, a, tuple(sorted(kw.items())))
            if (hit := _store.get(k)) and (clock.utcnow() - hit[0]).total_seconds() < seconds:
                return hit[1]
            _store[k] = (clock.utcnow(), v := fn(*a, **kw))
            return v
        inner.clear = lambda: [_store.pop(x) for x in [x for x in _store
                                                     if x[0] == fn.__qualname__]]
        return inner
    return deco
