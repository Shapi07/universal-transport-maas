"""Bounded, per-process cooldown for repeated failed credential checks."""
from collections import OrderedDict
from contextlib import contextmanager
from hashlib import sha256
from math import ceil
from threading import Lock
from time import monotonic

from fastapi import HTTPException

_windows = OrderedDict()
_lock = Lock()


@contextmanager
def guard(operation, email):
    key = operation, sha256(email.strip().lower().encode()).digest()
    # Reserve a slot before expensive verification, including concurrent calls.
    with _lock:
        now = monotonic()
        expiry, count = _windows.get(key, (0, 0))
        if expiry <= now:
            expiry, count = now + 60, 0
        if count >= 8:
            raise HTTPException(429, "Too many attempts. Please wait.",
                                headers={"Retry-After": str(ceil(expiry - now))})
        _windows[key] = (expiry, count + 1)
        _windows.move_to_end(key)
        if len(_windows) > 4096:
            _windows.popitem(last=False)
    yield
    # Reaching this point means verification succeeded.
    with _lock:
        if _windows.get(key, (None,))[0] == expiry:
            _windows.pop(key, None)
