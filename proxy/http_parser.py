MAX_HEAD = 64 * 1024  # refuse request heads bigger than this


class BadRequest(Exception):
    pass


def read_request(sock):
    """Read one HTTP request from sock.

    Returns (method, path, version, headers, body). headers is a dict with
    lowercase names. Returns None if the client closed before sending anything.
    """
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = sock.recv(4096)
        if not chunk:
            if not data:
                return None
            raise BadRequest("connection closed mid-request")
        data += chunk
        if len(data) > MAX_HEAD:
            raise BadRequest("request head too large")

    head, body = data.split(b"\r\n\r\n", 1)
    lines = head.decode("iso-8859-1").split("\r\n")
    try:
        method, path, version = lines[0].split(" ")
    except ValueError:
        raise BadRequest(f"bad request line: {lines[0]!r}")

    headers = {}
    for line in lines[1:]:
        name, sep, value = line.partition(":")
        if not sep:
            raise BadRequest(f"bad header line: {line!r}")
        headers[name.strip().lower()] = value.strip()

    # Body: read exactly Content-Length bytes (chunked uploads not supported).
    try:
        length = int(headers.get("content-length", 0))
    except ValueError:
        raise BadRequest("bad Content-Length")
    while len(body) < length:
        chunk = sock.recv(4096)
        if not chunk:
            raise BadRequest("connection closed mid-body")
        body += chunk
    return method, path, version, headers, body[:length]


def build_request(method, path, version, headers, body):
    """Turn parsed parts back into raw bytes, forcing Connection: close
    so the backend ends the response by closing the socket."""
    headers = dict(headers, connection="close")
    lines = [f"{method} {path} {version}"]
    lines += [f"{name}: {value}" for name, value in headers.items()]
    return ("\r\n".join(lines) + "\r\n\r\n").encode("iso-8859-1") + body
