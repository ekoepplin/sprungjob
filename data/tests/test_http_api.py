"""The real client against a local HTTP server: no request to BA."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from jobsuche.api import ApiBlocked, HttpJobsucheApi


@pytest.fixture
def server():
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append((self.path, {k.lower(): v for k, v in self.headers.items()}))
            blocked = "blocked" in self.path
            self.send_response(429 if "throttled" in self.path else 403 if "forbidden" in self.path else 200)
            self.send_header("X-API-BLOCKED", "1" if blocked else "0")
            self.end_headers()
            self.wfile.write(json.dumps({"maxErgebnisse": 3}).encode())

        def log_message(self, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}/jobs", seen
    httpd.shutdown()


def test_sends_the_api_key_and_returns_the_body(server):
    url, seen = server
    status, _, body = HttpJobsucheApi(url, pause=0).search({"veroeffentlichtseit": 1, "size": 1})
    assert (status, body) == (200, {"maxErgebnisse": 3})
    path, headers = seen[0]
    assert path == "/jobs?veroeffentlichtseit=1&size=1"
    assert headers["x-api-key"] == "jobboerse-jobsuche"


def test_stops_for_good_on_a_block(server):
    url, seen = server
    api = HttpJobsucheApi(url, pause=0)
    with pytest.raises(ApiBlocked):
        api.search({"q": "blocked"})
    with pytest.raises(ApiBlocked):
        api.search({"q": "fine"})
    assert len(seen) == 1


@pytest.mark.parametrize("q", ["throttled", "forbidden"])
def test_stops_for_good_on_429_or_403_without_the_block_header(server, q):
    url, seen = server
    api = HttpJobsucheApi(url, pause=0)
    with pytest.raises(ApiBlocked):
        api.search({"q": q})
    with pytest.raises(ApiBlocked):
        api.detail("10000-1234567890-S")
    assert len(seen) == 1
