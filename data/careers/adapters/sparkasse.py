"""Sparkassen-Finanzgruppe central job market API (perbility-checkin; verified live 2026-12-27).

GET https://www.sparkasse.de/api/job-market/jobs/search?offset=&limit= → {"jobs": {"count": n, "items": [...]}}
Keyless JSON; one source covers the whole savings-banks group (~520 institutes) with institute and
location per job. Items carry title, contentSections (HTML), careerWebsite, salary min/max and more;
the payload is the item unchanged. Pagination: `offset`/`limit` (limit 100 verified).

params: limit (optional, default 100).
"""

import json
from typing import Any, Mapping

from ..http import Http, checked_get
from . import Fetched, SchemaDrift, check_required

BASE = "https://www.sparkasse.de/api/job-market/jobs/search"
REQUIRED = ["id", "title"]


def fetch(http: Http, params: Mapping[str, Any]) -> Fetched:
    limit = int(params.get("limit", 100))
    items, offset, reported = [], 0, None
    while True:
        body = json.loads(checked_get(http, BASE, {"offset": offset, "limit": limit}))
        jobs = body.get("jobs")
        if not isinstance(jobs, dict):
            raise SchemaDrift("answer has no jobs object")
        if reported is None:
            reported = jobs.get("count")
            if reported is None:
                raise SchemaDrift("answer has no jobs.count")
        page = jobs.get("items") or []
        items += page
        offset += len(page)
        if len(page) < limit or offset >= reported:
            break
    check_required(items, REQUIRED)
    postings = [(str(i["id"]), i) for i in items]
    return Fetched(postings, reported)
