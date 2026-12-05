import json
import os
import threading

BACKENDS = [("127.0.0.1", 8001), ("127.0.0.1", 8002), ("127.0.0.1", 8003)]

_lock = threading.Lock()
_next = 0
_up = {b: True for b in BACKENDS}
_active = {b: 0 for b in BACKENDS}


def _load_strategy():
    """Read 'strategy' from proxy/config.json, default to round_robin."""
    path = os.path.join(os.path.dirname(__file__), "config.json")
    try:
        with open(path) as f:
            return json.load(f).get("strategy", "round_robin")
    except (OSError, ValueError):
        return "round_robin"


STRATEGY = _load_strategy()


def pick_backend():
    """Return (host, port) of a healthy backend, or None if all are down."""
    global _next
    with _lock:
        n = len(BACKENDS)
        best = None
        for i in range(n):
            idx = (_next + i) % n
            backend = BACKENDS[idx]
            if not _up[backend]:
                continue
            if STRATEGY != "least_connections":
                best = idx
                break
            if best is None or _active[backend] < _active[BACKENDS[best]]:
                best = idx
        if best is None:
            return None
        _next = (best + 1) % n
        chosen = BACKENDS[best]
        _active[chosen] += 1
        return chosen


def mark_done(backend):
    """Call when a request finishes."""
    with _lock:
        if _active.get(backend, 0) > 0:
            _active[backend] -= 1


def set_status(backend, is_up):
    """Called by health.py to mark a backend up or down."""
    with _lock:
        _up[backend] = is_up


def get_backends():
    return list(BACKENDS)
