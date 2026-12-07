# networks-proxy

A reverse proxy and load balancer written in Python using raw TCP sockets (the `socket` module only, no web frameworks).

Clients send HTTP requests to the proxy on port 8080. The proxy picks one of three backend servers, forwards the request, and sends the backend's response back to the client.

Features:

- **Load balancing:** round-robin or least-connections, chosen in `proxy/config.json`.
- **Health checks:** a background thread checks every backend every 3 seconds and stops sending traffic to backends that are down.
- **Concurrency:** one thread per client, so a slow client does not block the others.
- **Error responses:** `502 Bad Gateway` when no backend can answer, `400 Bad Request` for malformed requests.
- **GET cache:** repeated GET requests are served from memory for 30 seconds.
- **Request logging:** one line per request with client, backend, status, cache HIT/MISS and time.
- **IPv4 and IPv6:** the proxy accepts connections on both.

## Requirements

- Python 3.9 or newer. No packages to install.
- Docker with Docker Compose, to run the three backends.
- IPv6 enabled on the machine running the proxy (it is on by default on Windows, macOS and Linux).

## Setup

```
git clone https://github.com/Emiliano0614/networks-proxy.git
cd networks-proxy
docker compose up --build -d
```

This builds the backend image and starts three containers:

| Container | Address on your machine | Answers with |
|---|---|---|
| `backend1` | `localhost:8001` | `Backend A answered` |
| `backend2` | `localhost:8002` | `Backend B answered` |
| `backend3` | `localhost:8003` | `Backend C answered` |

Check that they are up with `curl http://localhost:8001/`.

## Run

Start the proxy **from the repository root**:

```
python proxy/server.py
```

Then send a request through it:

```
curl -i http://localhost:8080/
```

Stop the proxy with Ctrl+C. It prints `[proxy] shutting down` and closes the port.

Run from the repository root, not with `python -m proxy.server`: the modules in `proxy/` import each other by plain name (`import balancer`), which only works when `proxy/` is the script's folder.

Stop the backends with `docker compose down`.

## Configuration

Edit `proxy/config.json`, then restart the proxy.

```json
{
  "listen_host": "::",
  "listen_port": 8080,
  "strategy": "round_robin",
  "cache": true
}
```

| Key | Meaning |
|---|---|
| `listen_host` | Address to listen on. `"::"` means every interface, IPv4 and IPv6. If IPv6 is disabled on your machine, see the comment in `main()` in `proxy/server.py`. |
| `listen_port` | Port the proxy listens on. |
| `strategy` | `"round_robin"` sends requests to backends in turn. `"least_connections"` sends each request to the backend with the fewest requests in progress. |
| `cache` | `true` serves repeated GET requests from the cache for 30 seconds. Set it to `false` to see load balancing: with the cache on, every repeat of the same URL is answered by the cache, not a backend. |

## How to test

Run all commands from the repository root.

**Load balancing.** Set `"cache": false` in `proxy/config.json`, start the backends and the proxy, then:

```
python tests/load_test.py 300
```

It sends 300 requests and prints how many each backend answered. With round-robin, the split is 33% each.

**Failover.** While the proxy runs, stop one backend:

```
docker stop backend2
```

Within 3 seconds the proxy log shows `[health] 127.0.0.1:8002 is DOWN`, and requests go only to A and C. Start it again with `docker start backend2`.

**502 Bad Gateway.** Stop all three backends (`docker stop backend1 backend2 backend3`). `curl -i http://localhost:8080/` returns `502 Bad Gateway`.

**400 Bad Request.** Send a request that is not valid HTTP:

```
python -c "import socket; s = socket.create_connection(('localhost', 8080)); s.sendall(b'garbage\r\n\r\n'); print(s.recv(4096).decode())"
```

**Cache.** With `"cache": true`, run `curl http://localhost:8080/` twice. The proxy log shows `MISS` for the first request and `HIT` for the second.

**Unit tests.** These test the balancer, cache and health checker directly, without the proxy:

| Command | What it checks |
|---|---|
| `python tests/test_balancer.py` | Round-robin order, skipping a down backend, `None` when all are down |
| `python tests/test_least_connections.py` | Least-connections picks the least busy backend |
| `python tests/test_cache.py` | Cache get/put, TTL expiry, hit and miss counts |
| `python tests/test_health.py` | Watches health checks for 30 seconds; stop and start `backend2` in another terminal while it runs |

Each test prints what to expect, then the actual result.

## Sample output

Proxy log:

```
[proxy] listening on [::]:8080 (round_robin)
[health] 127.0.0.1:8001 is UP
[health] 127.0.0.1:8002 is UP
[health] 127.0.0.1:8003 is UP
20:32:04 [proxy] ::1 "GET / HTTP/1.1" -> 127.0.0.1:8001 200 MISS 2.8ms
20:32:04 [proxy] ::1 "GET / HTTP/1.1" -> cache 200 HIT 0.2ms
20:32:04 [proxy] ::1 "GET /a?x=2 HTTP/1.1" -> 127.0.0.1:8003 200 MISS 1.5ms
20:32:04 [proxy] ::1 "POST / HTTP/1.1" -> 127.0.0.1:8001 501 - 12.3ms
19:59:08 [proxy] 127.0.0.1 "-" -> - 400 (bad request line: 'garbage')
```

Each request line shows: time, client IP, request, the backend that answered (or `cache`), status code, cache result (`HIT`, `MISS`, or `-` when the request is not cacheable), and total time.

Load test with the cache off:

```
Sent 60 requests to http://localhost:8080/
  Backend A answered: 20 (33%)
  Backend B answered: 20 (33%)
  Backend C answered: 20 (33%)
```

## Project layout

```
proxy/
  server.py           Accepts clients, one thread each; forwards to a backend; cache; 400/502; logging
  http_parser.py      Reads and parses one HTTP request from a socket; rebuilds it for the backend
  config.json         Listen address, port, balancing strategy, cache on/off
  balancer.py         Picks a backend: round-robin or least-connections (thread-safe)
  health.py           Background thread that checks each backend every 3 seconds
  cache.py            In-memory GET cache with a 30-second TTL
backends/
  app.py              Small HTTP server that answers "Backend <name> answered"
  Dockerfile          Image for the backends
docker-compose.yml    Runs three backends on ports 8001, 8002, 8003
tests/                Load test and unit tests (see "How to test")
```

## Authors

| Name | GitHub | Role | Files |
|---|---|---|---|
| Josue Torres | [Jwizzlee](https://github.com/Jwizzlee) | Partner A: proxy core | `proxy/server.py`, `proxy/http_parser.py`, `proxy/config.json` |
| Emiliano Prado | [Emiliano0614](https://github.com/Emiliano0614) | Partner B: balancer, health checks, cache, backends, tests | `proxy/balancer.py`, `proxy/health.py`, `proxy/cache.py`, `backends/`, `docker-compose.yml`, `tests/` |

## Demo

### Two laptops

Laptop 1 runs the backends and the proxy. Laptop 2 is the client. Both must be on the same network.

1. On laptop 1, start the backends and the proxy (see [Setup](#setup) and [Run](#run)).
2. Find laptop 1's IP address: `ipconfig` on Windows, `ip addr` on Linux, `ipconfig getifaddr en0` on macOS.
3. On Windows, allow incoming connections on port 8080. In an administrator PowerShell:

   ```
   New-NetFirewallRule -DisplayName "networks-proxy 8080" -Direction Inbound -Protocol TCP -LocalPort 8080 -Action Allow
   ```

4. On laptop 2, send requests to laptop 1's IP address:

   ```
   curl http://<laptop-1-ip>:8080/
   ```

   Repeat the command (with `"cache": false`) to see the answer rotate between A, B and C. The proxy log on laptop 1 shows laptop 2's IP address as the client.

5. After the demo, remove the firewall rule: `Remove-NetFirewallRule -DisplayName "networks-proxy 8080"`.

### Wireshark capture

Capture on the proxy machine to show both halves of each request: client to proxy, then proxy to backend.

1. Choose the interface:
   - Two-laptop demo: the Wi-Fi or Ethernet interface, for client-to-proxy traffic.
   - Single machine: the loopback interface ("Adapter for loopback traffic capture" on Windows, which needs Npcap; `lo` or `lo0` on Linux and macOS).
2. Use this display filter:

   ```
   tcp.port == 8080 || tcp.port in {8001 8002 8003}
   ```

3. Send one request through the proxy. Right-click a packet, then choose **Follow > TCP Stream** to see the full HTTP request and response.

Things to point out:

- The TCP handshake (SYN, SYN-ACK, ACK) on port 8080, then a second, separate connection from the proxy to a backend port.
- The request the proxy sends to the backend has `connection: close`. The backend closes the connection after its response, which tells the proxy the response is complete.
- Requests with the cache on: a `HIT` has a client connection on port 8080 but no backend connection.
