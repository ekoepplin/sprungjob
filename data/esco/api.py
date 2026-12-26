"""Thin client for the public ESCO REST API (https://ec.europa.eu/esco/api). No key, no account."""

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Protocol, Sequence

BASE = "https://ec.europa.eu/esco/api/"


class Api(Protocol):
    def get(self, path: str, params: Sequence[tuple[str, str]]) -> dict[str, Any]: ...


class UrllibApi:
    """GET with retries; `pause` seconds before each request keeps the crawl polite (~1,050 requests)."""

    def __init__(self, pause: float = 0.2, retries: int = 4, timeout: float = 60):
        self.pause, self.retries, self.timeout = pause, retries, timeout

    def get(self, path: str, params: Sequence[tuple[str, str]]) -> dict[str, Any]:
        url = BASE + path + "?" + urllib.parse.urlencode(list(params))
        for attempt in range(self.retries):
            time.sleep(self.pause)
            try:
                with urllib.request.urlopen(url, timeout=self.timeout) as resp:
                    return json.load(resp)
            except urllib.error.HTTPError as e:
                if e.code < 500 or attempt == self.retries - 1:  # 4xx is a bug in the request, not flakiness
                    raise
            except Exception:  # noqa: BLE001 — network error or timeout; retried, then re-raised
                if attempt == self.retries - 1:
                    raise
            time.sleep(2 + 3 * attempt)
        raise AssertionError("unreachable")
