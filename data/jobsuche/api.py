"""The seam to the BA Jobsuche search API: one method, `search(params) -> (status, headers, body)`."""

import http.client
import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Mapping, Protocol

log = logging.getLogger(__name__)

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


class NoResponse(RuntimeError):
    """No HTTP answer at all (connection dropped, reset or timed out), also after the retries.

    A detail without an answer is skipped; a later run fetches it (#141, run 50784999867)."""


class ConnectionLost(ApiBlocked):
    """BA stopped answering: MAX_NO_RESPONSES requests in a row without a response, or a search page without one.

    A subclass of ApiBlocked, so every caller treats it like a block: no further request, load what was fetched."""


RETRY_WAITS = (5.0, 30.0)  # seconds before each retry of a request that got no answer
MAX_NO_RESPONSES = 5  # requests in a row without an answer (after their retries) before the client gives up

# Failures without an HTTP status. HTTPError (a status) is handled before these; URLError, RemoteDisconnected
# (http.client.HTTPException), ConnectionResetError and TimeoutError (OSError) are all retried.
_NO_ANSWER = (urllib.error.URLError, http.client.HTTPException, OSError)


class HttpJobsucheApi:
    """Real client: sequential requests, a pause before each one, stop on a block.

    A request without an answer is retried after RETRY_WAITS; still none raises NoResponse (detail) or
    ConnectionLost (search, and after MAX_NO_RESPONSES in a row)."""

    def __init__(self, url: str = SEARCH_URL, pause: float = 1.0, timeout: float = 60,
                 detail_url: str = DETAIL_URL, retry_waits: tuple[float, ...] = RETRY_WAITS):
        self.url, self.detail_url, self.pause, self.timeout = url, detail_url, pause, timeout
        self.retry_waits = retry_waits
        self.requests = 0
        self.blocked = False
        self.no_responses = 0  # in a row

    def _get(self, url: str, params) -> tuple[int, Mapping[str, str], dict]:
        """One GET with the pause, the retries and the block rule. `params` only labels errors."""
        if self.blocked:
            raise ApiBlocked("an earlier response was blocked; refusing to send another request")
        req = urllib.request.Request(url, headers=HEADERS)
        for attempt, wait in enumerate((self.pause, *self.retry_waits)):
            time.sleep(wait)
            self.requests += 1
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    status, headers, raw = r.status, r.headers, r.read()
                break
            except urllib.error.HTTPError as e:
                status, headers, raw = e.code, e.headers, e.read()
                break
            except _NO_ANSWER as e:
                log.warning("No response for %s (attempt %s): %r", dict(params), attempt + 1, e)
                error = e
        else:
            self.no_responses += 1
            if self.no_responses >= MAX_NO_RESPONSES:
                self.blocked = True
                raise ConnectionLost(f"{self.no_responses} requests in a row without a response") from error
            raise NoResponse(f"no response for {dict(params)}") from error
        self.no_responses = 0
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

    def search(self, params):
        try:
            return self._get(f"{self.url}?{urllib.parse.urlencode(params)}", params)
        except NoResponse as e:
            # A Cell's pages can't be skipped like one Job: stop and load what was fetched.
            self.blocked = True
            raise ConnectionLost(str(e)) from e

    def detail(self, refnr: str):
        """One Job's detail payload (#141): `pc/v4/jobdetails/{base64(refnr)}`, same key, pause and block rule.

        The id is standard base64 of the plain reference number (docs/sources/jobsuche.md §5).
        """
        import base64

        code = base64.b64encode(refnr.encode()).decode()
        return self._get(self.detail_url.format(code), {"jobdetails": refnr})
