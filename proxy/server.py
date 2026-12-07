import json
import logging
import os
import socket
import sys
import threading
import time

import balancer
import cache
import health
import http_parser

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")
BACKEND_TIMEOUT = 5  # seconds
ACCEPT_TIMEOUT = 1   # seconds; lets Ctrl+C through on Windows while idle in accept()

# logging, not print: its handler takes a lock, so lines from different threads never interleave.
logging.basicConfig(stream=sys.stdout, level=logging.INFO, format="%(asctime)s [proxy] %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("proxy")


def error_response(status, reason):
    """A complete plain-text HTTP response the proxy sends itself."""
    body = f"{status} {reason}\n".encode()
    head = (
        f"HTTP/1.1 {status} {reason}\r\n"
        "Content-Type: text/plain\r\n"
        f"Content-Length: {len(body)}\r\n"
        "Connection: close\r\n"
        "\r\n"
    )
    return head.encode() + body


BAD_REQUEST = error_response(400, "Bad Request")
BAD_GATEWAY = error_response(502, "Bad Gateway")


def load_config():
    with open(CONFIG_PATH) as f:
        return json.load(f)


# Off in config.json for the load-balancing demo, or every repeat GET is served by the cache.
CACHE_ON = load_config().get("cache", True)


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


def handle_client(client, addr):
    start = time.time()
    # IPv4 clients on a dual-stack socket show up as ::ffff:127.0.0.1
    client_ip = addr[0].removeprefix("::ffff:")
    with client:
        try:
            request = http_parser.read_request(client)
        except http_parser.BadRequest as e:
            client.sendall(BAD_REQUEST)
            log.info('%s "-" -> - 400 (%s)', client_ip, e)
            return
        if request is None:  # client connected and closed without sending anything
            return
        method, path, version = request[:3]
        request_line = f"{method} {path} {version}"

        # Only GET is cached; the key is the path, query string included.
        # shortcut: ignores Cache-Control and Vary headers; fine for these backends, not for real sites.
        cache_key = f"GET {path}" if method == "GET" and CACHE_ON else None
        response = cache.get(cache_key) if cache_key else None
        if response is not None:
            cache_state, backend_name = "HIT", "cache"
        else:
            cache_state = "MISS" if cache_key else "-"
            response, backend_name = proxy_to_backend(request)
            if cache_key and status_of(response) == "200":  # never cache errors like 502
                cache.put(cache_key, response)  # cache.TTL = 30s
        client.sendall(response)

    ms = (time.time() - start) * 1000
    log.info('%s "%s" -> %s %s %s %.1fms',
             client_ip, request_line, backend_name, status_of(response), cache_state, ms)


def status_of(response):
    """Status code from the first line, e.g. b'HTTP/1.0 200 OK' -> '200'."""
    return response.split(b" ", 2)[1].decode("iso-8859-1")


def proxy_to_backend(request):
    """Forward the request to a backend the balancer picks.
    Returns (response_bytes, backend_name); a 502 if no backend could answer."""
    backend = balancer.pick_backend()
    if backend is None:  # health checks marked every backend down
        return BAD_GATEWAY, "-"
    try:
        response = forward(http_parser.build_request(*request), backend)
    except OSError:  # backend died since the last health check, or timed out
        response = BAD_GATEWAY
    finally:
        balancer.mark_done(backend)
    if not response:  # backend closed without answering
        response = BAD_GATEWAY
    return response, f"{backend[0]}:{backend[1]}"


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
    try:
        while True:
            try:
                client, client_addr = server.accept()
            except socket.timeout:
                continue  # wake up every second so Python can handle Ctrl+C
            # Accepted sockets don't inherit the 1s timeout: they stay blocking.
            # One thread per client, so a slow client can't block the others.
            # daemon=True: these threads don't keep the process alive on Ctrl+C.
            threading.Thread(target=handle_client, args=(client, client_addr), daemon=True).start()
    except KeyboardInterrupt:
        print("[proxy] shutting down", flush=True)
    finally:
        server.close()


if __name__ == "__main__":
    main()
