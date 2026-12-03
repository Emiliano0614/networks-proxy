import threading

BACKENDS = [("127.0.0.1", 8001), ("127.0.0.1", 8002), ("127.0.0.1", 8003)]

_lock = threading.Lock()
_next = 0
_up = {b: True for b in BACKENDS}


def pick_backend():
    """Return (host, port) of a healthy backend, or None if all are down."""
    global _next
    with _lock:
        for _ in range(len(BACKENDS)):
            backend = BACKENDS[_next]
            _next = (_next + 1) % len(BACKENDS)
            if _up[backend]:
                return backend
        return None


def mark_done(backend):
    """Call when a request finishes (used later by least-connections)."""
    pass


def set_status(backend, is_up):
    """Called by health.py to mark a backend up or down."""
    with _lock:
        _up[backend] = is_up


def get_backends():
    return list(BACKENDS)
