import os
from http.server import BaseHTTPRequestHandler, HTTPServer

NAME = os.environ.get("BACKEND_NAME", "?")

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = f"Backend {NAME} answered\n".encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass

HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
