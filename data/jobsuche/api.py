"""The seam to the BA Jobsuche search API: one method, `search(params) -> (status, headers, body)`."""

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Mapping, Protocol

SEARCH_URL = "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v6/jobs"
DETAIL_URL = "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v4/jobdetails/{}"
# The key is public (BA's own web app uses it), see ADR 0003.
HEADERS = {"X-API-Key": "jobboerse-jobsuche", "User-Agent": "Mozilla/5.0"}


class JobsucheApi(Protocol):
    def search(self, params: Mapping[str, Any]) -> tuple[int, Mapping[str, str], dict]:
        """Returns HTTP status, response headers (lower-case names) and the JSON body."""
        ...


class ApiBlocked(RuntimeError):
    """BA answered with `X-API-BLOCKED != 0`: no further request may be sent."""


def check_blocked(headers, params, status: int = 200) -> None:
    """The block rule, shared by the real client and the fake: raises `ApiBlocked` on `x-api-blocked != 0`,
    and on HTTP 429/403 (rate limit without the header; #141 guardrail)."""
    if headers.get("x-api-blocked", "0") != "0":
        raise ApiBlocked(f"X-API-BLOCKED={headers['x-api-blocked']} for {dict(params)}")
    if status in (403, 429):
        raise ApiBlocked(f"HTTP {status} for {dict(params)}")


class HttpJobsucheApi:
    """Real client: sequential requests, a pause before each one, stop on a block."""

    def __init__(self, url: str = SEARCH_URL, pause: float = 1.0, timeout: float = 60):
        self.url, self.pause, self.timeout = url, pause, timeout
        self.requests = 0
        self.blocked = False

    def search(self, params):
        if self.blocked:
            raise ApiBlocked("an earlier response was blocked; refusing to send another request")
        time.sleep(self.pause)
        req = urllib.request.Request(f"{self.url}?{urllib.parse.urlencode(params)}", headers=HEADERS)
        self.requests += 1
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                status, headers, raw = r.status, r.headers, r.read()
        except urllib.error.HTTPError as e:
            status, headers, raw = e.code, e.headers, e.read()
        headers = {k.lower(): v for k, v in headers.items()}
        try:
            check_blocked(headers, params, status)
        except ApiBlocked:
            self.blocked = True
            raise
        try:
            body = json.loads(raw) if raw else {}
        except ValueError:
            body = {}
        return status, headers, body

    def detail(self, refnr: str):
        """One Job's detail payload (#141): `pc/v4/jobdetails/{base64(refnr)}`, same key, pause and block rule.

        The id is standard base64 of the plain reference number (docs/sources/jobsuche.md §5).
        """
        import base64

        if self.blocked:
            raise ApiBlocked("an earlier response was blocked; refusing to send another request")
        code = base64.b64encode(refnr.encode()).decode()
        time.sleep(self.pause)
        req = urllib.request.Request(DETAIL_URL.format(code), headers=HEADERS)
        self.requests += 1
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                status, headers, raw = r.status, r.headers, r.read()
        except urllib.error.HTTPError as e:
            status, headers, raw = e.code, e.headers, e.read()
        headers = {k.lower(): v for k, v in headers.items()}
        try:
            check_blocked(headers, {"jobdetails": refnr}, status)
        except ApiBlocked:
            self.blocked = True
            raise
        try:
            body = json.loads(raw) if raw else {}
        except ValueError:
            body = {}
        return status, headers, body
