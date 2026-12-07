import socket
import threading
import time

import balancer

CHECK_INTERVAL = 3   # seconds between checks
TIMEOUT = 1.5        # seconds to wait for connect and for the reply


def _is_alive(backend):
    """A backend is UP only if it answers GET / with an HTTP 200.

    Just opening a TCP connection is not enough: right after `docker start`,
    Docker's port mapping accepts connections before the app inside the
    container is listening, then resets them.
    """
    host, port = backend
    request = (
        f"GET / HTTP/1.1\r\n"
        f"Host: {host}:{port}\r\n"
        f"Connection: close\r\n\r\n"
    ).encode()
    try:
        with socket.create_connection(backend, timeout=TIMEOUT) as s:
            s.settimeout(TIMEOUT)
            s.sendall(request)
            data = b""
            while b"\r\n" not in data and len(data) < 1024:
                chunk = s.recv(1024)
                if not chunk:        # closed before sending a status line
                    break
                data += chunk
    except OSError:                  # refused, reset, or timed out
        return False
    parts = data.split(b"\r\n", 1)[0].split(b" ", 2)
    return len(parts) >= 2 and parts[0].startswith(b"HTTP/1.") and parts[1] == b"200"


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