"""Stands in for a phone or chat service in tests: prints every notification it is sent."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer


class Inbox(BaseHTTPRequestHandler):
    def do_POST(self):
        print("received:", json.loads(self.rfile.read(int(self.headers["Content-Length"])))["text"], flush=True)
        self.send_response(204)
        self.end_headers()

    def log_message(self, *_):
        pass


HTTPServer(("", 8080), Inbox).serve_forever()
