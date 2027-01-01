"""One adapter per ATS type (not per company). Every adapter is `fetch(http, params) -> Fetched`.

The payload stays as the site sent it (parsed to a dict); normalising happens in dbt. Each adapter declares the
fields it needs (`REQUIRED`): a payload without them means the site changed its schema, and the whole source
fails with `SchemaDrift` instead of loading silent nulls (payload contract, #159).
"""

from dataclasses import dataclass
from typing import Any, Callable, Iterable, Mapping

from ..http import Http


@dataclass
class Fetched:
    postings: list[tuple[str, dict]]  # (native_id, payload)
    reported_total: int | None  # what the site says it has; None if it does not say


class SchemaDrift(RuntimeError):
    """A payload misses a field the adapter's contract requires."""


def get_path(payload: Mapping[str, Any], path: str) -> Any:
    """`a.b.c` lookup; None when any step is missing."""
    value: Any = payload
    for key in path.split("."):
        if not isinstance(value, Mapping) or key not in value:
            return None
        value = value[key]
    return value


def check_required(payloads: Iterable[Mapping[str, Any]], required: Iterable[str]) -> None:
    """Raise `SchemaDrift` naming the first missing (or empty) required field."""
    for payload in payloads:
        for path in required:
            if get_path(payload, path) in (None, ""):
                raise SchemaDrift(f"required field {path!r} missing in a payload")


def adapters() -> dict[str, Callable[[Http, Mapping[str, Any]], Fetched]]:
    from . import (beesite, dzbank, greenhouse, helaba, jsonld, rss2, rss_j2w, smartrecruiters,
                   sparkasse, workday)
    return {"smartrecruiters": smartrecruiters.fetch, "rss_j2w": rss_j2w.fetch, "workday": workday.fetch,
            "rss2": rss2.fetch, "greenhouse": greenhouse.fetch, "sparkasse": sparkasse.fetch,
            "beesite": beesite.fetch, "helaba": helaba.fetch, "jsonld": jsonld.fetch,
            "dzbank": dzbank.fetch}
