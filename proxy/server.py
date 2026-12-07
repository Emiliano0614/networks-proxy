import json
import os
import socket
import threading

import balancer
import health
import http_parser

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")
BACKEND_TIMEOUT = 5  # seconds
ACCEPT_TIMEOUT = 1   # seconds; lets Ctrl+C through on Windows while idle in accept()

BAD_GATEWAY_BODY = b"502 Bad Gateway: no backend available\n"
BAD_GATEWAY = (
    b"HTTP/1.1 502 Bad Gateway\r\n"
    b"Content-Type: text/plain\r\n"
    b"Content-Length: " + str(len(BAD_GATEWAY_BODY)).encode() + b"\r\n"
    b"Connection: close\r\n"
    b"\r\n" + BAD_GATEWAY_BODY
)


def load_config():
    with open(CONFIG_PATH) as f:
        return json.load(f)


def forward(request_bytes, backend):
    """Send the request to the backend and return its full response bytes."""
    with socket.create_connection(backend, timeout=BACKEND_TIMEOUT) as s:
        s.sendall(request_bytes)
        chunks = []
        while True:
            chunk = s.recv(4096)
            if not chunk:  # backend closed: response complete (Connection: close)
                break
            chunks.append(chunk)
    return b"".join(chunks)


def handle_client(client):
    with client:
        request = http_parser.read_request(client)
        if request is None:
            return
        backend = balancer.pick_backend()
        if backend is None:  # health checks marked every backend down
            client.sendall(BAD_GATEWAY)
            return
        try:
            response = forward(http_parser.build_request(*request), backend)
        except OSError:  # backend died since the last health check, or timed out
            response = BAD_GATEWAY
        finally:
            balancer.mark_done(backend)
        client.sendall(response)


def main():
    config = load_config()
    addr = (config["listen_host"], config["listen_port"])
    # One IPv6 socket with dual-stack on accepts both ::1 and 127.0.0.1,
    # so "localhost" connects at once instead of waiting ~2s for the IPv4 fallback.
    # shortcut: fails if IPv6 is disabled on the machine; then set listen_host to "0.0.0.0" and drop the IPv6 args.
    server = socket.create_server(addr, family=socket.AF_INET6, dualstack_ipv6=True, backlog=100)
    server.settimeout(ACCEPT_TIMEOUT)
    health.start()
    print(f"[proxy] listening on [{addr[0]}]:{addr[1]} ({balancer.STRATEGY})", flush=True)
    while True:
        try:
            client, _ = server.accept()
        except socket.timeout:
            continue  # wake up every second so Python can handle Ctrl+C
        # Accepted sockets don't inherit the 1s timeout: they stay blocking.
        # One thread per client, so a slow client can't block the others.
        # daemon=True: these threads don't keep the process alive on Ctrl+C.
        threading.Thread(target=handle_client, args=(client,), daemon=True).start()


if __name__ == "__main__":
    main()
