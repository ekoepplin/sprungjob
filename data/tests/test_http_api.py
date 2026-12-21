"""The real client against a local HTTP server: no request to BA."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from jobsuche.api import MAX_NO_RESPONSES, ApiBlocked, ConnectionLost, HttpJobsucheApi, NoResponse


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


@pytest.fixture
def dropping_server():
    """Closes the connection without a response for the first `state["drop"]` requests (RemoteDisconnected)."""
    state = {"drop": 0, "seen": 0}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            state["seen"] += 1
            if state["drop"] > 0:
                state["drop"] -= 1
                self.close_connection = True
                return  # no status line: the client raises http.client.RemoteDisconnected
            self.send_response(200)
            self.send_header("X-API-BLOCKED", "0")
            self.end_headers()
            self.wfile.write(json.dumps({"ok": True}).encode())

        def log_message(self, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_port}"
    yield HttpJobsucheApi(f"{base}/jobs", detail_url=f"{base}/details/{{}}", pause=0, retry_waits=(0, 0)), state
    httpd.shutdown()


def test_detail_retries_a_dropped_connection(dropping_server):
    api, state = dropping_server
    state["drop"] = 2
    status, _, body = api.detail("10000-1234567890-S")
    assert (status, body, state["seen"]) == (200, {"ok": True}, 3)


def test_detail_without_any_response_raises_no_response_and_the_next_job_goes_on(dropping_server):
    api, state = dropping_server
    state["drop"] = 3  # first try + 2 retries
    with pytest.raises(NoResponse):
        api.detail("10000-1234567890-S")
    assert api.detail("10000-1234567891-S")[0] == 200


def test_consecutive_no_responses_stop_the_client_like_a_block(dropping_server):
    api, state = dropping_server
    state["drop"] = 10**6
    for _ in range(MAX_NO_RESPONSES - 1):
        with pytest.raises(NoResponse):
            api.detail("10000-1234567890-S")
    with pytest.raises(ConnectionLost):
        api.detail("10000-1234567890-S")
    assert isinstance(ConnectionLost("x"), ApiBlocked)
    seen = state["seen"]
    with pytest.raises(ApiBlocked):
        api.search({"q": "x"})
    assert state["seen"] == seen, "no request after the connection was given up"


def test_search_without_any_response_gives_up_like_a_block(dropping_server):
    api, state = dropping_server
    state["drop"] = 3
    with pytest.raises(ConnectionLost):
        api.search({"q": "x"})
    assert state["seen"] == 3
