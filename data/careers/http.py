"""The seam to employer career sites: `get(url, params)` and `post_json(url, body)`, each `-> (status, headers, body)`.

Shared by every adapter, so pacing and the block rule live in one place (same rule as `jobsuche.api.check_blocked`:
403/429 = the site does not want us; stop that source, never retry around it).
"""

import http.client
import json
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Mapping, Protocol

import certifi

# Names us honestly (bot convention "compatible; name/version"), no browser impersonation. No contact URL: the adidas
# feed resets the connection for any User-Agent that contains a URL (tested 2026-12-21, curl exit 92).
USER_AGENT = "Mozilla/5.0 (compatible; sprungjob-careers/0.1)"

# certifi's bundle instead of the platform trust store: jobs.dkb.de and karriere.nordlb.de failed
# verification against the macOS keychain store locally (2026-12-27) while certifi verifies them.
SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())


class Http(Protocol):
    def get(self, url: str, params: Mapping[str, Any] | None = None,
            headers: Mapping[str, str] | None = None) -> tuple[int, Mapping[str, str], bytes]:
        """HTTP status, response headers (lower-case names), body. `headers`: extra request headers."""
        ...

    def post_json(self, url: str, body: Mapping[str, Any], referer: str | None = None,
                  headers: Mapping[str, str] | None = None) -> tuple[int, Mapping[str, str], bytes]:
        """POST a JSON body (search APIs such as Workday CXS); same return shape as `get`.

        `referer`/`headers`: browser-like Origin/Referer/Sec-Fetch headers and per-request overrides pointing at
        the same site; Workday fronts the CXS API with a Cloudflare challenge that passes what the career-site
        frontend sends and rejects a bare one (observed 2026-12-21: 429 cf-mitigated=challenge vs 200).
        """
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


def checked_post_json(http: Http, url: str, body: Mapping[str, Any], referer: str | None = None,
                      headers: Mapping[str, str] | None = None) -> bytes:
    status, _, raw = http.post_json(url, body, referer=referer, headers=headers)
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

    def get(self, url, params=None, headers=None):
        if params:
            url = f"{url}?{urllib.parse.urlencode(params)}"
        request_headers = {"User-Agent": USER_AGENT, "Accept": "application/json, */*;q=0.8"}
        if headers:
            request_headers.update(headers)
        return self._send(urllib.request.Request(url, headers=request_headers))

    def post_json(self, url, body, referer=None, headers=None):
        request_headers = {"User-Agent": USER_AGENT, "Accept": "application/json", "Content-Type": "application/json"}
        if referer:
            request_headers |= {"Origin": referer, "Referer": referer, "Sec-Fetch-Mode": "cors",
                                "Sec-Fetch-Site": "same-origin", "Sec-Fetch-Dest": "empty"}
        if headers:
            request_headers.update(headers)
        return self._send(urllib.request.Request(url, data=json.dumps(body).encode(),
                                                 headers=request_headers, method="POST"))

    def _send(self, request):
        time.sleep(self.pause)
        self.requests += 1
        try:
            with urllib.request.urlopen(request, timeout=self.timeout, context=SSL_CONTEXT) as response:
                return response.status, {k.lower(): v for k, v in response.headers.items()}, response.read()
        except urllib.error.HTTPError as e:
            return e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, e.read() or b""
        except (http.client.IncompleteRead, socket.timeout, urllib.error.URLError) as e:
            # Transient network abort (ING careers dropped a listing mid-read, 2026-12-27): one retry,
            # never around a block (403/429 above are returned, not raised).
            time.sleep(self.pause)
            self.requests += 1
            try:
                with urllib.request.urlopen(request, timeout=self.timeout, context=SSL_CONTEXT) as response:
                    return response.status, {k.lower(): v for k, v in response.headers.items()}, response.read()
            except urllib.error.HTTPError as e2:
                return e2.code, {k.lower(): v for k, v in (e2.headers or {}).items()}, e2.read() or b""
