"""Helaba careers JSON API (Drupal site; endpoint found in the page source, verified live 2026-12-27).

GET https://www.helaba.com/de/karriere/jobs/api/results?page=N (0-based)
→ {"total": n, "page": N, "per_page": 10, "results": [{"nid", "title", "url", "date", "datetime",
   "location", "details": [...]}]}
`per_page` is fixed at 10 server-side (a per_page parameter is ignored). The list item is the payload;
the detail page (result.url) adds the full text and is not fetched here.

params: none.
"""

import json
from typing import Any, Mapping

from ..http import Http, checked_get
from . import Fetched, SchemaDrift, check_required

BASE = "https://www.helaba.com/de/karriere/jobs/api/results"
REQUIRED = ["nid", "title", "url"]


def fetch(http: Http, params: Mapping[str, Any]) -> Fetched:
    results, page, reported = [], 0, None
    while True:
        body = json.loads(checked_get(http, BASE, {"page": page}))
        if reported is None:
            reported = body.get("total")
            if reported is None:
                raise SchemaDrift("answer has no total")
        items = body.get("results") or []
        results += items
        page += 1
        if not items or (reported is not None and len(results) >= reported):
            break
    check_required(results, REQUIRED)
    return Fetched([(str(r["nid"]), r) for r in results], reported)
