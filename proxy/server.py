import json
import os
import socket
import threading

import balancer
import http_parser

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")
BACKEND_TIMEOUT = 5  # seconds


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
        try:
            response = forward(http_parser.build_request(*request), backend)
        finally:
            balancer.mark_done(backend)
        client.sendall(response)


def main():
    config = load_config()
    addr = (config["listen_host"], config["listen_port"])
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(addr)
    server.listen(100)
    print(f"[proxy] listening on {addr[0]}:{addr[1]} ({balancer.STRATEGY})", flush=True)
    while True:
        client, _ = server.accept()
        # One thread per client, so a slow client can't block the others.
        # daemon=True: these threads don't keep the process alive on Ctrl+C.
        threading.Thread(target=handle_client, args=(client,), daemon=True).start()


if __name__ == "__main__":
    main()
