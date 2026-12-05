import threading
import time

TTL = 30  # seconds a cached response stays valid

_lock = threading.Lock()
_store = {}   # key -> (response_bytes, expires_at)
_hits = 0
_misses = 0


def get(key):
    """Return the cached response for key, or None if missing or expired."""
    global _hits, _misses
    with _lock:
        entry = _store.get(key)
        if entry is not None:
            response, expires_at = entry
            if expires_at > time.time():
                _hits += 1
                return response
            del _store[key]
        _misses += 1
        return None


def put(key, response, ttl=None):
    """Store a response for ttl seconds (defaults to TTL)."""
    if ttl is None:
        ttl = TTL
    with _lock:
        _store[key] = (response, time.time() + ttl)


def stats():
    """Counts for the /proxy-stats page."""
    with _lock:
        return {"hits": _hits, "misses": _misses, "entries": len(_store)}
