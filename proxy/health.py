import socket
import threading
import time

import balancer

CHECK_INTERVAL = 3   # seconds between checks
TIMEOUT = 1          # seconds to wait for a backend


def _is_alive(backend):
    try:
        with socket.create_connection(backend, timeout=TIMEOUT):
            return True
    except OSError:
        return False


def _loop(interval):
    last = {}
    while True:
        for backend in balancer.get_backends():
            alive = _is_alive(backend)
            balancer.set_status(backend, alive)
            if last.get(backend) != alive:
                state = "UP" if alive else "DOWN"
                print(f"[health] {backend[0]}:{backend[1]} is {state}", flush=True)
                last[backend] = alive
        time.sleep(interval)


def start(interval=CHECK_INTERVAL):
    """Start the background health-check thread. Call once at proxy startup."""
    t = threading.Thread(target=_loop, args=(interval,), daemon=True)
    t.start()
    return t
