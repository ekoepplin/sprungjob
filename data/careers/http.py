"""The seam to employer career sites: `get(url, params)` and `post_json(url, body)`, each `-> (status, headers, body)`.

Shared by every adapter, so pacing and the block rule live in one place (same rule as `jobsuche.api.check_blocked`:
403/429 = the site does not want us; stop that source, never retry around it).
"""

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Mapping, Protocol

# Names us honestly (bot convention "compatible; name/version"), no browser impersonation. No contact URL: the adidas
# feed resets the connection for any User-Agent that contains a URL (tested 2026-12-21, curl exit 92).
USER_AGENT = "Mozilla/5.0 (compatible; sprungjob-careers/0.1)"


class Http(Protocol):
    def get(self, url: str, params: Mapping[str, Any] | None = None) -> tuple[int, Mapping[str, str], bytes]:
        """HTTP status, response headers (lower-case names), body."""
        ...

    def post_json(self, url: str, body: Mapping[str, Any]) -> tuple[int, Mapping[str, str], bytes]:
        """POST a JSON body (search APIs such as Workday CXS); same return shape as `get`."""
        ...


class Blocked(RuntimeError):
    """The site answered 403 or 429: stop this source for this run."""


class HttpError(RuntimeError):
    """Any other non-200 answer."""


def checked_get(http: Http, url: str, params: Mapping[str, Any] | None = None) -> bytes:
    """GET that raises `Blocked` on 403/429 and `HttpError` on any other non-200 status."""
    status, _, body = http.get(url, params)
    raise_for(status, url)
    return body


def checked_post_json(http: Http, url: str, body: Mapping[str, Any]) -> bytes:
    status, _, raw = http.post_json(url, body)
    raise_for(status, url)
    return raw


def raise_for(status: int, url: str) -> None:
    if status in (403, 429):
        raise Blocked(f"HTTP {status} for {url}")
    if status != 200:
        raise HttpError(f"HTTP {status} for {url}")


class UrllibHttp:
    """Real client: sequential, a pause before each request."""

    def __init__(self, pause: float = 1.0, timeout: float = 60):
        self.pause, self.timeout, self.requests = pause, timeout, 0

    def get(self, url, params=None):
        if params:
            url = f"{url}?{urllib.parse.urlencode(params)}"
        return self._send(urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json, */*;q=0.8"}))

    def post_json(self, url, body):
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json", "Content-Type": "application/json"}
        return self._send(urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST"))

    def _send(self, request):
        time.sleep(self.pause)
        self.requests += 1
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return response.status, {k.lower(): v for k, v in response.headers.items()}, response.read()
        except urllib.error.HTTPError as e:
            return e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, e.read() or b""
